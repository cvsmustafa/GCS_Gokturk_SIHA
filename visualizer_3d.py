import pyqtgraph.opengl as gl
import numpy as np
from PyQt5.QtGui import QVector3D
from pyqtgraph.opengl import MeshData
from stl import mesh
import os

class DroneVisualizer(gl.GLViewWidget):
    def __init__(self, stl_path="Fenrir.STL"):
        super().__init__()
        # Kamera Ayarı: Modeli çaprazdan gör
        self.setCameraPosition(distance=40, elevation=25, azimuth=-45)
        self.setBackgroundColor('#0a0f1a')
        
        # 1. Zemin Izgarası
        grid = gl.GLGridItem()
        grid.scale(2, 2, 1)
        grid.setColor((0.3, 0.3, 0.3, 0.2))
        self.addItem(grid)
        
        # Uçak mesh objesi (Ana taşıyıcı bu olacak)
        self.aircraft_mesh = None
        
        if os.path.exists(stl_path):
            self.load_stl_model(stl_path)
        else:
            print(f"HATA: {stl_path} bulunamadı!")
            self.create_dummy_box()

    def add_local_axes(self):
        """Uçağın burnuna ve kanatlarına renkli eksenler ekler"""
        if self.aircraft_mesh is None: return
        
        axis_length = 20
        
        # X EKSENİ (BURUN - KIRMIZI)
        x_line = gl.GLLinePlotItem(
            pos=np.array([[0, 0, 0], [axis_length, 0, 0]]),
            color=(1, 0, 0, 1), width=4
        )
        x_line.setParentItem(self.aircraft_mesh) # Uçağa bağla
        
        # Y EKSENİ (SAĞ KANAT - YEŞİL)
        y_line = gl.GLLinePlotItem(
            pos=np.array([[0, 0, 0], [0, axis_length, 0]]),
            color=(0, 1, 0, 1), width=4
        )
        y_line.setParentItem(self.aircraft_mesh) # Uçağa bağla
        
        # Z EKSENİ (ÜST - MAVİ)
        z_line = gl.GLLinePlotItem(
            pos=np.array([[0, 0, 0], [0, 0, axis_length]]),
            color=(0, 0, 1, 1), width=4
        )
        z_line.setParentItem(self.aircraft_mesh) # Uçağa bağla

    def load_stl_model(self, file_path):
        try:
            stl_data = mesh.Mesh.from_file(file_path)
            points = stl_data.points.reshape(-1, 3)
            faces = np.arange(points.shape[0]).reshape(-1, 3)
            
            # 1. Merkezleme
            center = (points.max(axis=0) + points.min(axis=0)) / 2
            points -= center
            
            # --- EKSEN DÜZELTME (SİZİN MODELİNİZE ÖZEL) ---
            # Mevcut durum: Z(Mavi)=Burun, X(Kırmızı)=Kanat, Y(Yeşil)=Yan
            # Olması gereken: X=Burun, Y=Kanat, Z=Üst
            
            temp_points = np.copy(points)
            points[:, 0] = temp_points[:, 2]  # Eski Z'yi (Burun) yeni X yap
            points[:, 1] = temp_points[:, 0]  # Eski X'i (Kanat) yeni Y yap
            points[:, 2] = temp_points[:, 1]  # Eski Y'yi yeni Z yap
            
            # Eğer burun hala arkaya bakıyorsa şu satırı ekleyin:
            # points[:, 0] *= -1 
            # --------------------------------------------

            # 2. Ölçekleme
            max_range = (points.max(axis=0) - points.min(axis=0)).max()
            scale_factor = 18.0 / max_range if max_range != 0 else 1
            points *= scale_factor
            
            mesh_data = MeshData(vertexes=points, faces=faces)
            
            # 3. Modeli Oluştur
            self.aircraft_mesh = gl.GLMeshItem(
                meshdata=mesh_data,
                smooth=True,
                drawEdges=True,
                edgeColor=(1, 1, 1, 0.3),
                color=(0.0, 0.8, 1.0, 0.7),
                shader='shaded' 
            )
            
            self.addItem(self.aircraft_mesh)
            self.add_local_axes()
            print(f"✓ {file_path} eksenleri düzeltilerek yüklendi.")
            
        except Exception as e:
            print(f"Hata: {e}")
    def update_pose(self, roll, pitch, yaw):
        """Uçağı ve üzerindeki eksenleri döndürür"""
        if self.aircraft_mesh:
            self.aircraft_mesh.resetTransform()
            
            # Dönüş sırası: Yaw (Z) -> Pitch (Y) -> Roll (X)
            self.aircraft_mesh.rotate(yaw, 0, 0, 1)
            self.aircraft_mesh.rotate(pitch, 0, 1, 0)
            self.aircraft_mesh.rotate(roll, 1, 0, 0)

    def create_dummy_box(self):
        """Dosya yoksa gösterilecek geçici kutu"""
        self.aircraft_mesh = gl.GLBoxItem(size=QVector3D(10,5,2), color=(0.2, 0.5, 0.8, 1))
        self.addItem(self.aircraft_mesh)
        self.add_local_axes()