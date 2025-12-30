import cv2
import mediapipe as mp
import pyautogui
import speech_recognition as sr
import pyttsx3
import threading
import time
import tkinter as tk

# Initialize MediaPipe and PyAutoGUI
mp_face_mesh = mp.solutions.face_mesh
face_mesh = mp_face_mesh.FaceMesh(refine_landmarks=True, max_num_faces=1)
screen_w, screen_h = pyautogui.size()
pyautogui.FAILSAFE = False

# Voice engine
engine = pyttsx3.init()
engine.setProperty('rate', 170)

# Calibration variables
calibrated = False
x_min, x_max, y_min, y_max = 0, 1, 0, 1

# Blink detection variables
prev_click_time = 0
blink_threshold = 0.012

# Tkinter GUI for accessibility
root = tk.Tk()
root.title("Eye Control Accessibility Menu")
root.geometry("350x280")
root.configure(bg="#121212")

info = tk.Label(root, text="Eye Control System\n(Voice + Eye + Blink)", fg="white", bg="#121212", font=("Arial", 14))
info.pack(pady=10)

status_label = tk.Label(root, text="Status: Ready", fg="#0aff0a", bg="#121212", font=("Arial", 11))
status_label.pack()

instructions = tk.Label(root, text="Commands:\n- Look: Move Cursor\n- Blink: Click\n- Voice: 'Open Chrome'\n- 'Scroll Up/Down'\n- 'Exit Program'", 
                        fg="lightgray", bg="#121212", font=("Arial", 10))
instructions.pack(pady=10)

# Voice command recognition in a separate thread
def voice_command_listener():
    recognizer = sr.Recognizer()
    with sr.Microphone() as source:
        while True:
            try:
                audio = recognizer.listen(source, timeout=3)
                command = recognizer.recognize_google(audio).lower()
                if "chrome" in command:
                    engine.say("Opening Chrome")
                    engine.runAndWait()
                    pyautogui.hotkey("win", "r")
                    pyautogui.typewrite("chrome\n")
                elif "scroll up" in command:
                    pyautogui.scroll(300)
                elif "scroll down" in command:
                    pyautogui.scroll(-300)
                elif "exit" in command:
                    engine.say("Closing the system")
                    engine.runAndWait()
                    root.destroy()
                    exit(0)
            except sr.WaitTimeoutError:
                continue
            except Exception:
                pass

# Start voice thread
threading.Thread(target=voice_command_listener, daemon=True).start()

# Function for eye calibration
def calibrate_system():
    global x_min, x_max, y_min, y_max, calibrated
    cap = cv2.VideoCapture(0)
    engine.say("Calibration started. Look at all four corners.")
    engine.runAndWait()

    recorded_x, recorded_y = [], []
    start_time = time.time()

    while time.time() - start_time < 8:
        ret, frame = cap.read()
        if not ret:
            continue
        frame = cv2.flip(frame, 1)
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        result = face_mesh.process(rgb)
        if result.multi_face_landmarks:
            landmarks = result.multi_face_landmarks[0].landmark
            left_eye = landmarks[474]
            recorded_x.append(left_eye.x)
            recorded_y.append(left_eye.y)
        cv2.imshow("Calibration", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()
    if recorded_x and recorded_y:
        x_min, x_max = min(recorded_x), max(recorded_x)
        y_min, y_max = min(recorded_y), max(recorded_y)
        calibrated = True
        engine.say("Calibration completed.")
        engine.runAndWait()
    else:
        engine.say("Calibration failed. Try again.")
        engine.runAndWait()

# Button for calibration
tk.Button(root, text="Calibrate Eyes", command=calibrate_system, bg="#0aff0a", fg="black", font=("Arial", 10, "bold"), width=20).pack(pady=5)

# Start webcam processing
def start_eye_control():
    cap = cv2.VideoCapture(0)
    global prev_click_time

    engine.say("Eye control started")
    engine.runAndWait()

    while True:
        ret, frame = cap.read()
        if not ret:
            break
        frame = cv2.flip(frame, 1)
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        output = face_mesh.process(rgb_frame)
        frame_h, frame_w, _ = frame.shape

        if output.multi_face_landmarks:
            landmarks = output.multi_face_landmarks[0].landmark

            # Iris and eyelid landmarks
            left_eye = landmarks[474]
            right_eye = landmarks[475]
            left_top, left_bottom = landmarks[159], landmarks[145]
            right_top, right_bottom = landmarks[386], landmarks[374]

            # Eye coordinates
            eye_x, eye_y = left_eye.x, left_eye.y
            if calibrated:
                # Normalize using calibration data
                eye_x = (eye_x - x_min) / (x_max - x_min)
                eye_y = (eye_y - y_min) / (y_max - y_min)
            eye_x = min(max(eye_x, 0), 1)
            eye_y = min(max(eye_y, 0), 1)

            screen_x = screen_w * eye_x
            screen_y = screen_h * eye_y
            pyautogui.moveTo(screen_x, screen_y, duration=0.05)

            # Visual feedback crosshair
            cv2.circle(frame, (int(left_eye.x * frame_w), int(left_eye.y * frame_h)), 3, (0, 255, 0), -1)
            cv2.circle(frame, (int(right_eye.x * frame_w), int(right_eye.y * frame_h)), 3, (0, 255, 0), -1)

            # Blink detection
            left_dist = abs(left_top.y - left_bottom.y)
            right_dist = abs(right_top.y - right_bottom.y)

            # One-eye blink actions
            current_time = time.time()
            if left_dist < blink_threshold and right_dist > blink_threshold:
                pyautogui.click(button="left")
                status_label.config(text="Left Click (Left Eye Blink)", fg="#ffeb3b")
                prev_click_time = current_time
            elif right_dist < blink_threshold and left_dist > blink_threshold:
                pyautogui.click(button="right")
                status_label.config(text="Right Click (Right Eye Blink)", fg="#03a9f4")
                prev_click_time = current_time
            elif left_dist < blink_threshold and right_dist < blink_threshold:
                if current_time - prev_click_time > 1:
                    pyautogui.click()
                    status_label.config(text="Both Eye Blink - Click", fg="#ff9800")
                    prev_click_time = current_time

            # Scroll by gaze
            if eye_y < 0.3:
                pyautogui.scroll(300)
            elif eye_y > 0.7:
                pyautogui.scroll(-300)

            # Gaze zone detection
            if eye_x < 0.3:
                zone = "LEFT"
            elif eye_x > 0.7:
                zone = "RIGHT"
            else:
                zone = "CENTER"
            cv2.putText(frame, f"ZONE: {zone}", (30, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 0), 2)

        cv2.imshow("Eye Control System", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()
    status_label.config(text="System stopped", fg="#ff5555")
    engine.say("Eye control stopped")
    engine.runAndWait()

# Button to start main system
tk.Button(root, text="Start Eye Control", command=lambda: threading.Thread(target=start_eye_control).start(),
          bg="#2196f3", fg="white", font=("Arial", 10, "bold"), width=20).pack(pady=5)

# Exit button
tk.Button(root, text="Exit", command=root.destroy, bg="#ff5555", fg="white", font=("Arial", 10, "bold"), width=20).pack(pady=5)

engine.say("System ready. Please calibrate before starting eye control.")
engine.runAndWait()
root.mainloop()