# face_recognizer.py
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
        # Load model FaceNet pretrained
        self.model = InceptionResnetV1(pretrained='vggface2').eval().to(self.device)
        self.base_transforms = transforms.Compose([
            transforms.Resize((160, 160)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.5, 0.5, 0.5], std=[0.5, 0.5, 0.5])
        ])
        # Cơ sở dữ liệu embedding đã lưu
        self.employee_db = {}

    def load_employee_db(self, pickle_path):
        try:
            import pickle
            with open(pickle_path, "rb") as f:
                self.employee_db = pickle.load(f)
            print(f"Đã tải thành công database với {len(self.employee_db)} khuôn mặt")
            return True
        except Exception as e:
            print("Không load được database embedding:", e)
            return False

    def recognize(self, face_image):
        """
        face_image: ảnh khuôn mặt dạng BGR (numpy array)
        Trả về (employee_name, similarity) nếu nhận diện thành công, ngược lại (None, 0)
        """
        # Chuyển đổi ảnh BGR sang RGB và tạo PIL image
        image_rgb = cv2.cvtColor(face_image, cv2.COLOR_BGR2RGB)
        pil_img = Image.fromarray(image_rgb)
        img_tensor = self.base_transforms(pil_img).unsqueeze(0).to(self.device)
        with torch.no_grad():
            embedding = self.model(img_tensor).cpu().numpy()[0]

        best_score = 0
        best_employee = None

        # So sánh embedding của ảnh với từng embedding trong database
        for employee, data in self.employee_db.items():
            db_emb = data["embedding"]
            sim = np.dot(embedding, db_emb) / (np.linalg.norm(embedding) * np.linalg.norm(db_emb))
            if sim > best_score and sim >= self.threshold:
                best_score = sim
                best_employee = employee

        return best_employee, best_score