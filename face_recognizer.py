import cv2
import numpy as np
import torch
from facenet_pytorch import InceptionResnetV1
from torchvision import transforms
from PIL import Image

class SimpleFaceRecognizer:
    def __init__(self, threshold=0.7, device=None):
        self.threshold = threshold
        self.device = device if device is not None else ('cuda' if torch.cuda.is_available() else 'cpu')
        self.model = InceptionResnetV1(pretrained='vggface2').eval().to(self.device)

        self.base_transforms = transforms.Compose([
            transforms.Resize((160, 160)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.5, 0.5, 0.5], std=[0.5, 0.5, 0.5])
        ])

        self.employee_db = {}

        # Load face detector HaarCascade (nhẹ, nhanh)
        self.face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

    def load_employee_db(self, pickle_path):
        try:
            import pickle
            with open(pickle_path, "rb") as f:
                self.employee_db = pickle.load(f)
            print(f"[INFO] Loaded employee database with {len(self.employee_db)} faces.")
            return True
        except Exception as e:
            print("[ERROR] Cannot load embedding database:", e)
            return False

    def has_face(self, image):
        """
        Dùng OpenCV Haarcascade để detect nhanh có mặt người hay không
        """
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30))
        return len(faces) > 0

    def recognize(self, face_image):
        """
        Nhận diện khuôn mặt sau khi đã detect có mặt.
        """
        if not self.has_face(face_image):
            return None, 0

        # Nếu có mặt thì mới chạy nhận diện
        image_rgb = cv2.cvtColor(face_image, cv2.COLOR_BGR2RGB)
        pil_img = Image.fromarray(image_rgb)
        img_tensor = self.base_transforms(pil_img).unsqueeze(0).to(self.device)

        with torch.no_grad():
            embedding = self.model(img_tensor).cpu().numpy()[0]

        best_score = 0
        best_employee = None

        for employee, data in self.employee_db.items():
            db_emb = data["embedding"]
            sim = np.dot(embedding, db_emb) / (np.linalg.norm(embedding) * np.linalg.norm(db_emb))
            if sim > best_score and sim >= self.threshold:
                best_score = sim
                best_employee = employee

        return best_employee, best_score