import os
import tempfile
import wave
import time
import pyaudio
from pynput import mouse
import pyautogui
import pyperclip
from groq import Groq
import tkinter as tk

# Set up Groq client
client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

# Mouse button state
mouse_button_pressed = False
listener = None

# Status overlay window
class StatusOverlay:
    def __init__(self):
        self.root = None
        self.label = None

    def show(self, text, color):
        """Show or update the overlay with given text and color."""
        if self.root is None:
            self.root = tk.Tk()
            self.root.overrideredirect(True)  # No window decorations
            self.root.attributes('-topmost', True)  # Always on top
            self.root.attributes('-alpha', 0.9)  # Slight transparency

            # Position at top-center of screen
            screen_width = self.root.winfo_screenwidth()
            window_width = 200
            x = (screen_width - window_width) // 2
            self.root.geometry(f"{window_width}x40+{x}+10")

            self.label = tk.Label(
                self.root,
                text=text,
                font=("Arial", 14, "bold"),
                fg="white",
                bg=color,
                padx=20,
                pady=8
            )
            self.label.pack(fill="both", expand=True)
        else:
            self.label.config(text=text, bg=color)

        self.root.update()

    def hide(self):
        """Hide the overlay."""
        if self.root:
            self.root.destroy()
            self.root = None
            self.label = None

overlay = StatusOverlay()

def on_click(x, y, button, pressed):
    global mouse_button_pressed
    # Mouse button 4 is x1 (back button), button 5 is x2 (forward button)
    if button == mouse.Button.x1:
        mouse_button_pressed = pressed

def start_mouse_listener():
    """Start a background mouse listener."""
    global listener
    listener = mouse.Listener(on_click=on_click)
    listener.start()

def record_audio(sample_rate=16000, channels=1, chunk=1024):
    """
    Record audio from the microphone while mouse button 4 is held down.
    """
    global mouse_button_pressed
    p = pyaudio.PyAudio()
    stream = p.open(
        format=pyaudio.paInt16,
        channels=channels,
        rate=sample_rate,
        input=True,
        frames_per_buffer=chunk,
    )

    print("Press and hold Mouse Button 4 (side back button) to start recording...")
    frames = []

    # Wait for button press
    while not mouse_button_pressed:
        time.sleep(0.01)

    print("Recording... (Release to stop)")
    overlay.show("Recording...", "#e74c3c")  # Red

    # Record while button is held
    while mouse_button_pressed:
        data = stream.read(chunk, exception_on_overflow=False)
        frames.append(data)

    print("Recording finished.")
    stream.stop_stream()
    stream.close()
    p.terminate()

    return frames, sample_rate


def save_audio(frames, sample_rate):
    """
    Save recorded audio to a temporary WAV file.
    """
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_audio:
        wf = wave.open(temp_audio.name, "wb")
        wf.setnchannels(1)
        wf.setsampwidth(pyaudio.PyAudio().get_sample_size(pyaudio.paInt16))
        wf.setframerate(sample_rate)
        wf.writeframes(b"".join(frames))
        wf.close()
        return temp_audio.name


def transcribe_audio(audio_file_path):
    """
    Transcribe audio using Groq's Whisper implementation.
    """
    try:
        with open(audio_file_path, "rb") as file:
            transcription = client.audio.transcriptions.create(
                file=(os.path.basename(audio_file_path), file.read()),
                model="whisper-large-v3",
                prompt="""The audio is by a programmer discussing programming issues, the programmer mostly uses python and might mention python libraries or reference code in his speech.""",
                response_format="text",
                language="en",
            )
        return transcription  # This is now directly the transcription text
    except Exception as e:
        print(f"An error occurred: {str(e)}")
        return None


def copy_transcription_to_clipboard(text):
    """
    Copy the transcribed text to clipboard using pyperclip.
    """
    pyperclip.copy(text)
    pyautogui.hotkey("ctrl", "v")


def main():
    # Start mouse listener in background
    start_mouse_listener()
    print("Mouse listener started.")

    while True:
        # Record audio
        frames, sample_rate = record_audio()

        # Save audio to temporary file
        temp_audio_file = save_audio(frames, sample_rate)

        # Transcribe audio
        print("Transcribing...")
        overlay.show("Transcribing...", "#f39c12")  # Yellow/Orange
        transcription = transcribe_audio(temp_audio_file)

        # Copy transcription to clipboard
        if transcription:
            print("\nTranscription:")
            print(transcription)
            print("Copying transcription to clipboard...")
            copy_transcription_to_clipboard(transcription)
            overlay.show("Done!", "#27ae60")  # Green
            print("Transcription copied to clipboard and pasted into the application.")
            time.sleep(0.5)  # Show "Done" briefly
            overlay.hide()
        else:
            print("Transcription failed.")
            overlay.hide()

        # Clean up temporary file
        os.unlink(temp_audio_file)

        print("\nReady for next recording. Press Mouse Button 4 to start.")


if __name__ == "__main__":
    main()
