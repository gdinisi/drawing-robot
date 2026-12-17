import glob
import serial
import cv2
import time

from module.constante import *


def ouvrir_arduino() -> serial.Serial:
    """Ouvre le câble vers l'Arduino ; réessaie toutes les 2 s tant qu'il est absent (câble débranché)."""
    while True:
        try:
            arduino = serial.Serial(PORT_ARDUINO, VITESSE, timeout=1)
            arduino.reset_input_buffer()
            return arduino
        except (serial.SerialException, OSError) as e:
            print(f"[setup] câble Arduino indisponible ({e}), nouvel essai dans 2 s", flush=True)
            time.sleep(2)


def source_camera():
    """La webcam USB par son nom stable : après un débranchement elle peut revenir en /dev/video1 au lieu de
    /dev/video0 (constaté le 05/11). Repli sur ID_CAM si le nom n'est pas trouvé."""
    chemins = sorted(glob.glob("/dev/v4l/by-id/*-video-index0"))
    return chemins[0] if chemins else ID_CAM


def configurer_camera(cam) -> None:
    cam.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))   # nécessaire au-delà de 640 x 480
    cam.set(cv2.CAP_PROP_FRAME_WIDTH, CAM_LARGEUR)
    cam.set(cv2.CAP_PROP_FRAME_HEIGHT, CAM_HAUTEUR)


def rouvrir_camera(cam) -> None:
    """Après un débranchement de la webcam : la referme et la rouvre (même objet, utilisé par main.py)."""
    cam.release()
    time.sleep(1)
    cam.open(source_camera(), cv2.CAP_V4L2)
    configurer_camera(cam)


def setup()->tuple:
    arduino = ouvrir_arduino()
    cam = cv2.VideoCapture(source_camera(), cv2.CAP_V4L2)
    configurer_camera(cam)
    return arduino,cam

def closing(arduino,cam):
    if arduino and arduino.is_open:
        arduino.close() 
    if cam and cam.isOpened():
        cam.release()
