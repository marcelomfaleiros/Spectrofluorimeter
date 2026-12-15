import sys
import time
import random
import serial

from PyQt5.QtCore import QThread, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication, QWidget, QPushButton,
    QVBoxLayout, QLabel, QLineEdit,
    QHBoxLayout
)

import pyqtgraph as pg


# ==========================================
# THREAD DE AQUISIÇÃO
# ==========================================

class AcquisitionThread(QThread):

    new_data = pyqtSignal(float, float)
    status = pyqtSignal(str)
    finished_signal = pyqtSignal()
    error_signal = pyqtSignal(str)

    def __init__(self, arduino, wl_ini, wl_fin,
                 spex_display, steps_per_nm):

        super().__init__()

        self.arduino = arduino
        self.wl_ini = wl_ini
        self.wl_fin = wl_fin

        self.spex_display = spex_display
        self.steps_per_nm = steps_per_nm

        self.running = True

    def run(self):

        try:

            for wl in range(self.wl_ini, self.wl_fin + 1):

                if not self.running:
                    break

                # --------------------------
                # 1. Calcula deslocamento
                # --------------------------

                steps = round(
                    (wl - self.spex_display)
                    * self.steps_per_nm
                )

                # --------------------------
                # 2. Movimenta monocromador
                # --------------------------

                if steps != 0:

                    self.status.emit(
                        f"Movendo para {wl} nm..."
                    )

                    command = f"{steps}\r\n"

                    self.arduino.write(
                        command.encode()
                    )

                    # --------------------------
                    # 3. Aguarda DONE
                    # --------------------------

                    timeout = 30
                    start = time.monotonic()

                    while self.running:

                        if time.monotonic() - start > timeout:
                            raise TimeoutError(
                                "Timeout do motor"
                            )

                        response = self.arduino.readline()

                        response = response.decode(
                            errors="ignore"
                        ).strip()

                        if response == "DONE":
                            break

                    if not self.running:
                        break

                    # Atualiza posição conhecida
                    self.spex_display = wl

                # --------------------------
                # 4. Aquisição do detector
                # --------------------------

                self.status.emit(
                    f"Adquirindo {wl} nm..."
                )

                # Simulação de leitura
                intensity = random.uniform(0, 100)

                # --------------------------
                # 5. Envia dados para GUI
                # --------------------------

                self.new_data.emit(
                    float(wl),
                    float(intensity)
                )

            self.status.emit("Aquisição concluída")

        except Exception as e:

            self.error_signal.emit(str(e))

        finally:

            self.finished_signal.emit()

    def stop(self):

        self.running = False


# ==========================================
# INTERFACE GRÁFICA
# ==========================================

class MainWindow(QWidget):

    def __init__(self):

        super().__init__()

        self.setWindowTitle(
            "Monocromador - Aquisição"
        )

        self.resize(700, 500)

        # --------------------------
        # Parâmetros
        # --------------------------

        self.spex_display = 400.0
        self.steps_per_nm = 500

        self.wl_array = []
        self.intensity_array = []

        # --------------------------
        # Comunicação serial
        # --------------------------
        '''
        self.arduino = serial.Serial(
            port="COM4",
            baudrate=9600,
            timeout=0.2
        )

        time.sleep(2)
        '''
        # --------------------------
        # Interface
        # --------------------------

        self.wl_ini = QLineEdit("400")
        self.wl_fin = QLineEdit("450")

        self.status_label = QLabel(
            "Aguardando..."
        )

        self.start_button = QPushButton(
            "Iniciar"
        )

        self.stop_button = QPushButton(
            "Parar"
        )

        self.stop_button.setEnabled(False)

        # Gráfico
        self.graph = pg.PlotWidget()

        self.graph.setLabel(
            "bottom", "Wavelength", units="nm"
        )

        self.graph.setLabel(
            "left", "Intensity", units="a.u."
        )

        self.graph.showGrid(
            x=True, y=True, alpha=0.3
        )

        self.curve = self.graph.plot(
            pen="y",
            symbol="o"
        )

        # Layout
        layout = QVBoxLayout()

        row = QHBoxLayout()

        row.addWidget(QLabel("Inicial (nm):"))
        row.addWidget(self.wl_ini)

        row.addWidget(QLabel("Final (nm):"))
        row.addWidget(self.wl_fin)

        layout.addLayout(row)

        layout.addWidget(self.status_label)
        layout.addWidget(self.graph)
        layout.addWidget(self.start_button)
        layout.addWidget(self.stop_button)

        self.setLayout(layout)

        # Sinais dos botões
        self.start_button.clicked.connect(
            self.start_acquisition
        )

        self.stop_button.clicked.connect(
            self.stop_acquisition
        )

        self.thread = None

    # ======================================
    # INICIAR AQUISIÇÃO
    # ======================================

    def start_acquisition(self):

        if self.thread is not None and self.thread.isRunning():
            return

        self.wl_array = []
        self.intensity_array = []

        self.curve.setData([], [])

        wl_ini = int(self.wl_ini.text())
        wl_fin = int(self.wl_fin.text())

        self.thread = AcquisitionThread(
            self.arduino,
            wl_ini,
            wl_fin,
            self.spex_display,
            self.steps_per_nm
        )

        self.thread.new_data.connect(
            self.update_graph
        )

        self.thread.status.connect(
            self.update_status
        )

        self.thread.error_signal.connect(
            self.show_error
        )

        self.thread.finished_signal.connect(
            self.acquisition_finished
        )

        self.start_button.setEnabled(False)
        self.stop_button.setEnabled(True)

        self.thread.start()

    # ======================================
    # ATUALIZAR GRÁFICO
    # ======================================

    def update_graph(self, wl, intensity):

        self.wl_array.append(wl)
        self.intensity_array.append(intensity)

        self.curve.setData(
            self.wl_array,
            self.intensity_array
        )

    # ======================================
    # ATUALIZAR STATUS
    # ======================================

    def update_status(self, message):

        self.status_label.setText(message)

    # ======================================
    # ERROS
    # ======================================

    def show_error(self, message):

        self.status_label.setText(
            f"Erro: {message}"
        )

    # ======================================
    # PARAR
    # ======================================

    def stop_acquisition(self):

        if self.thread is not None:
            self.thread.stop()

        self.status_label.setText(
            "Solicitando parada..."
        )

    # ======================================
    # FINALIZAÇÃO
    # ======================================

    def acquisition_finished(self):

        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)

        self.status_label.setText(
            "Processo finalizado"
        )

        self.thread = None

    # ======================================
    # FECHAR PROGRAMA
    # ======================================

    def closeEvent(self, event):

        if self.thread is not None and self.thread.isRunning():

            self.thread.stop()

            if not self.thread.wait(5000):
                event.ignore()
                self.status_label.setText(
                    "Aguardando encerramento da thread..."
                )
                return

        if self.arduino.is_open:
            self.arduino.close()

        event.accept()


# ==========================================
# EXECUÇÃO
# ==========================================

if __name__ == "__main__":

    app = QApplication(sys.argv)

    window = MainWindow()
    window.show()

    sys.exit(app.exec_())

