import sys
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, 
    QVBoxLayout, QHBoxLayout, QPushButton, QLineEdit, QSizePolicy
)
from PySide6.QtGui import QPixmap, QPainter, QColor, QPen, QClipboard
from PySide6.QtCore import Qt, QRect, QPoint, QSize, QMargins

# --- 1. Custom Widget for Image and Cropping ---

class CropAreaWidget(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        
        # [PENTING] Set Size Policy untuk mencegah layout meregangkan widget
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        
        self.setCursor(Qt.CrossCursor)
        self.selection_rect = QRect()
        self.start_point = QPoint()
        self.end_point = QPoint()
        self.is_cropping = False
        
        self.original_image_size = QSize() 
        
        # [FIX] Style Sheet untuk menghilangkan border/margin default
        self.setStyleSheet("QLabel { border: none; padding: 0px; margin: 0px; }")
        self.setFrameStyle(QLabel.NoFrame)

    def set_image(self, file_path):
        pixmap = QPixmap(file_path)
        if pixmap.isNull():
            print("Error loading image.")
            return

        self.original_image_size = pixmap.size()
        
        # Tentukan ukuran maksimum (contoh 800x600, atau bisa dihitung dari window size)
        max_size = QSize(800, 600)
        
        scaled_pixmap = pixmap.scaled(
            max_size, Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        self.setPixmap(scaled_pixmap)
        
        # [FIX PENTING] Resize widget agar SAMA PERSIS dengan ukuran pixmap yang diskalakan
        self.resize(scaled_pixmap.size()) 
        self.updateGeometry() # Perbarui petunjuk ukuran untuk layout

    # Menggunakan event.position().toPoint() untuk mengatasi DeprecationWarning
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.is_cropping = True
            point = event.position().toPoint()
            self.start_point = point
            self.end_point = point
            self.selection_rect = QRect(self.start_point, self.end_point).normalized()
            self.update()

    def mouseMoveEvent(self, event):
        if self.is_cropping:
            self.end_point = event.position().toPoint()
            self.selection_rect = QRect(self.start_point, self.end_point).normalized()
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.is_cropping:
            self.is_cropping = False
            self.end_point = event.position().toPoint()
            self.selection_rect = QRect(self.start_point, self.end_point).normalized()
            self.update()
            # Tidak perlu memanggil get_ffmpeg_crop_command di sini, karena tombol akan memanggilnya

    def paintEvent(self, event):
        # [FIX MASK] Pastikan mask hanya digambar di atas area image
        super().paintEvent(event) 
        
        pixmap = self.pixmap()
        if pixmap is None: return

        image_display_rect = QRect(QPoint(0, 0), pixmap.size())

        if not self.selection_rect.isNull():
            painter = QPainter(self)
            
            # Draw a semi-transparent mask outside the selection
            painter.setBrush(QColor(0, 0, 0, 100)) 
            painter.setPen(Qt.NoPen)
            
            r = self.selection_rect.intersected(image_display_rect)
            
            # Gambar 4 area mask di luar seleksi tapi di dalam area gambar
            painter.drawRect(image_display_rect.x(), image_display_rect.y(), image_display_rect.width(), r.y())
            painter.drawRect(image_display_rect.x(), r.bottom(), image_display_rect.width(), image_display_rect.height() - r.bottom())
            painter.drawRect(image_display_rect.x(), r.y(), r.x(), r.height())
            painter.drawRect(r.right(), r.y(), image_display_rect.width() - r.right(), r.height())

            # Draw the selection border
            pen = QPen(Qt.green, 2, Qt.SolidLine)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(r)

    def get_ffmpeg_crop_command(self):
        """
        Mengembalikan string perintah FFmpeg crop filter: -filter:v "crop=w:h:x:y"
        """
        rect = self.selection_rect
        
        # 1. Pastikan ada gambar dan seleksi
        if self.pixmap() is None or self.original_image_size.isNull() or rect.isNull():
            return "-filter:v \"crop=0:0:0:0\" (Select an area first)"

        # 2. Ambil ukuran dari pixmap yang ditampilkan
        display_size = self.pixmap().size()
        
        # 3. Hitung faktor skala (asumsi skala seragam)
        scale_factor_x = self.original_image_size.width() / display_size.width()
        scale_factor_y = self.original_image_size.height() / display_size.height()
        
        # 4. Hitung nilai asli (original pixel values)
        # Pastikan kita menggunakan QRect yang sudah dinormalisasi (normalized)
        
        # Lebar dan Tinggi
        w_orig = int(rect.width() * scale_factor_x)
        h_orig = int(rect.height() * scale_factor_y)
        
        # Koordinat Top-Left (x dan y)
        x_orig = int(rect.x() * scale_factor_x)
        y_orig = int(rect.y() * scale_factor_y)

        # 5. Format perintah FFmpeg
        # Format: crop=w:h:x:y
        crop_filter = f"crop={w_orig}:{h_orig}:{x_orig}:{y_orig}"
        
        # Menggunakan format lengkap untuk CMD: -filter:v "..."
        ffmpeg_command = f'-filter:v "{crop_filter}"'
        
        return ffmpeg_command


# --- 2. Main Application Window ---

class CropEditorApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("FFmpeg Crop Editor (PySide6)")
        
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.layout = QVBoxLayout(self.central_widget)

        # 1. Crop Area Widget
        self.crop_widget = CropAreaWidget()
        self.layout.addWidget(self.crop_widget)

        # 2. Output and Copy Section
        output_widget = QWidget()
        output_layout = QHBoxLayout(output_widget)
        output_layout.setContentsMargins(0, 0, 0, 0) # Hilangkan margin ekstra

        self.ffmpeg_output = QLineEdit()
        self.ffmpeg_output.setReadOnly(True)
        self.ffmpeg_output.setText("Select an area and click 'Get Command'")
        
        self.get_command_button = QPushButton("Get Command")
        self.get_command_button.clicked.connect(self.update_ffmpeg_output)
        
        self.copy_button = QPushButton("Copy Command")
        self.copy_button.clicked.connect(self.copy_ffmpeg_command)

        output_layout.addWidget(QLabel("FFmpeg Filter:"))
        output_layout.addWidget(self.ffmpeg_output)
        output_layout.addWidget(self.get_command_button)
        output_layout.addWidget(self.copy_button)
        
        self.layout.addWidget(output_widget)

        # Muat gambar (Ganti dengan path file Anda)
        # Pastikan file 'image_951dd8.png' tersedia di direktori yang sama
        self.crop_widget.set_image("test.jpg") 
        
        # Ukuran awal window menyesuaikan ukuran widget + kontrol
        self.resize(self.crop_widget.size().width() + 50, self.crop_widget.size().height() + 100)


    def update_ffmpeg_output(self):
        """Memperbarui QLineEdit dengan perintah FFmpeg yang baru."""
        command = self.crop_widget.get_ffmpeg_crop_command()
        self.ffmpeg_output.setText(f"ffmpeg -i test.jpg {command} test_crop.jpg")

    def copy_ffmpeg_command(self):
        """Menyalin teks perintah FFmpeg yang valid ke clipboard."""
        command_text = self.ffmpeg_output.text()
        if command_text and command_text.startswith('ffmpeg -i'):
            clipboard = QApplication.clipboard()
            clipboard.setText(command_text)
            self.statusBar().showMessage("FFmpeg command copied to clipboard!", 3000)
        else:
             self.statusBar().showMessage("No valid FFmpeg command to copy.", 3000)

# --- 3. Run the Application ---

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = CropEditorApp()
    window.show()
    sys.exit(app.exec())