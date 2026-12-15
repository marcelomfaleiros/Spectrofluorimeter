# -*- coding: utf-8 -*-

"""
    Author: Marcelo Meira Faleiros
    State University of Campinas, Brazil

    Revision - 15/12/26
"""

import serial
import serial.tools.list_ports
from PyQt5 import QtWidgets, uic
from PyQt5.QtCore import QThread, pyqtSignal
import pyqtgraph as pg
import numpy as np
import keyboard
import time
from toast_file import Toast
import keithley617_visa as kt

STEPS_PER_NM = 500

# ==========================================
# THREAD DE CONTROLE E AQUISIÇÃO
# ==========================================

class AcquisitionThread(QThread):
    signal = pyqtSignal(object, object)
    status = pyqtSignal(str)
    finished_signal = pyqtSignal()
    thread_target = pyqtSignal(float)

    def __init__(self):
        
        super().__init__()

        self.wl_array = []
        self.pl_array = []
        self.data = ([], [])
                
        self.running = True

    def motor_busy(self, timeout=15.0):
        inicio = time.monotonic()
        while time.monotonic() - inicio < timeout:
            if self.arduino.in_waiting:
                resposta = self.arduino.readline().decode(
                    "utf-8", errors="ignore"
                ).strip()
                if resposta in ("DONE", "UPPER LIMIT", "LOWER LIMIT"):
                    return True
            time.sleep(0.005)

        return False
    
    def mono_control(self, target):
        steps = round((target - self.spex_display) * STEPS_PER_NM)
        self.arduino.write(f'move, {steps}\r\n'.encode())
        self.motor_busy(5 + abs(steps)*0.005)
        self.spex_display = target
        self.thread_target.emit(self.spex_display)

    def run(self):
        self.arduino.reset_input_buffer()
        self.wl_array = []
        self.pl_array = []
        x_array = np.arange(self.ini_emi_wl, (self.fin_emi_wl+self.stp_emi_wl), self.stp_emi_wl)

        for x in x_array:
            if keyboard.is_pressed('Escape'):
                break 
            x = round(x, 2)
            self.mono_control(x)            
            y = self.keithley.run()
            y = -1*y               
            self.wl_array.append(x)
            self.pl_array.append(y)

            self.signal.emit(self.wl_array.copy(), self.pl_array.copy())

        self.data = self.wl_array, self.pl_array

        self.finished.emit()

# ==========================================
# INTERFACE GRÁFICA
# ==========================================

class Spectrofluorimeter(QtWidgets.QMainWindow):
    
    '''
    Arduino Nano
    código arduino spex_ads1115_template  

    '''
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        uic.loadUi('fluorimeter_interface.ui', self)

        self.listar_portas_seriais()

        self.thread = AcquisitionThread()

        self.algn_exc_wl_lineEdit.setText("300.00")
        self.algn_emi_wl_lineEdit.setText("400.00")        
        self.wl_ini_em_lineEdit.setText("400.00")
        self.wl_fin_em_lineEdit.setText("700.00")
        self.wl_stp_em_lineEdit.setText("1.00")
        self.wl_exc_em_lineEdit.setText("300.00")
        self.wl_ini_ex_lineEdit.setText("200.00")
        self.wl_fin_ex_lineEdit.setText("400.00")
        self.wl_stp_ex_lineEdit.setText("2.00")
        self.wl_emi_ex_lineEdit.setText("550.00")
        self.spex_display_lineEdit.setText("400.00")
        self.target_wavelength_lineEdit.setText("410.00")
        self.calibrate_wavelength_lineEdit.setText("0")
                
        self.align_pushButton.clicked.connect(self.sample_alignment)
        self.em_meas_pushButton.clicked.connect(self.emission_spectrum)
        self.em_clean_pushButton.clicked.connect(self.graph_clear)
        self.ex_clean_pushButton.clicked.connect(self.graph_clear)
        self.em_save_pushButton.clicked.connect(self.save)
        self.ex_save_pushButton.clicked.connect(self.save)
        self.em_exit_pushButton.clicked.connect(self.exit)
        self.ex_exit_pushButton.clicked.connect(self.exit)
        self.move_pushButton.clicked.connect(self.move_to_target)
        self.startup_pushButton.clicked.connect(self.inst_startup)
        self.calibrate_pushButton.clicked.connect(self.wl_calibrate)

    def toast(self, texto, timeout=3000):
        self._toast = Toast(self, texto, timeout)
        self._toast.show_()

    def graph_utils(self, action=str, mode=str):
        if action == 'start':     
            self.graphicsView.clear()
            self.wl_array = []
            self.pl_array = []        
            self.graphicsView.showGrid(x=True, y=True, alpha=True)
            self.graphicsView.setLabel("left", "PMT current", units="A")
            if mode == 'spec':
                self.graphicsView.setLabel("bottom", "Wavelength", units="nm")
            elif mode == 'align':
                self.graphicsView.setLabel("bottom", "Time", units="s")
            self.dataset = self.graphicsView.plot(self.wl_array, self.pl_array) 
        elif action == 'clear':
            self.graphicsView.clear()                
            self.wl_array = []
            self.pl_array = []
            self.dataset = None

    def plot(self, wl_array, pl_array):
        self.wl_array = wl_array.copy()
        self.pl_array = pl_array.copy()
        self.dataset.setData(wl_array, pl_array, pen=None, symbol='o', clear=False)
        pg.QtWidgets.QApplication.processEvents()

    def listar_portas_seriais(self):
        self.comboBox.clear()
        portas = serial.tools.list_ports.comports()
        for porta in portas:
            self.comboBox.addItem(porta.device)

    def inst_startup(self): 
        try:
            #Keithley gpib startup
            self.thread.keithley = kt.Keithley617()
            self.thread.keithley.gpib_setup()
            self.thread.keithley.start_up_auto_config('Amperemeter')
            #Arduino startup
            comm_port = self.comboBox.currentText()   
            self.thread.arduino = serial.Serial(       
                port=comm_port,
                baudrate=115200,
                timeout=0.1
            )
            # Aguarda inicialização do Arduino
            if self.thread.arduino.is_open:
                self.toast("Arduino inicializado", 2000)
            else:
                self.toast("Aguarde: arduino inicializando", 2000)
            # Calibração inicial do espectrômetro
            self.thread.spex_display = float(self.spex_display_lineEdit.text())
        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "Erro de Hardware", 
                                    f"Falha na inicialização:\n{str(e)}")

    def wl_calibrate(self):
        self.thread.spex_display = float(self.calibrate_wavelength_lineEdit.text())            

    
    def save(self):
        file_data, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Salvar espectro", "", "CSV (*.csv);;TXT (*.txt)"
        )

        if file_data:
            # Obtém os dados diretamente do thread
            wl_array = self.thread.wl_array
            pl_array = self.thread.pl_array

            if len(wl_array) == 0:
                self.toast("Não existem dados para salvar.")
                return

            data = np.column_stack((wl_array, pl_array))

            np.savetxt(
                file_data,
                data,
                delimiter=",",
                header="Wavelength,Intensity",
                comments=""
            )

            self.toast("Dados salvos com sucesso!")


    def move_to_target(self):
        try:
            wavelength = float(self.target_wavelength_lineEdit.text())
            self.thread.mono_control(wavelength)
        except ValueError:
            print("Comprimento de onda inválido.")

    def sample_alignment(self):
        self.thread.arduino.reset_input_buffer()
        #1 - graph startup
        self.graph_utils('start', 'align')       
        #2 - emission wavelength
        target = float(self.algn_emi_wl_lineEdit.text())
        #serial arduino command to send monochromator to target
        self.thread.mono_control(target)
        self.spex_display = target
        #4 - acquire data from electronics
        t = 0
        while True:
            if keyboard.is_pressed('Escape'):
                break            
            y = self.thread.keithley.run()
            y = -1*y
            self.wl_array.append(t)
            self.pl_array.append(y)
            self.dataset.setData(self.wl_array, self.pl_array, pen=None, symbol='x')
            pg.Qt.QtWidgets.QApplication.processEvents()
            time.sleep(0.3)
            t += 1
    
    def emission_spectrum(self):        
        self.graph_utils('start', 'spec')        
        self.thread.signal.connect(self.plot)
        
        #set interface elements as Worker thread elements
        self.thread.algn_exc_wl = float(self.algn_exc_wl_lineEdit.text())
        self.thread.algn_emi_wl = float(self.algn_emi_wl_lineEdit.text())        
        self.thread.ini_emi_wl = float(self.wl_ini_em_lineEdit.text())
        self.thread.fin_emi_wl = float(self.wl_fin_em_lineEdit.text())
        self.thread.stp_emi_wl = float(self.wl_stp_em_lineEdit.text())
        self.thread.exc_emi_wl = float(self.wl_exc_em_lineEdit.text())
        self.thread.wl_ini_ex = float(self.wl_ini_ex_lineEdit.text())
        self.thread.wl_fin_ex = float(self.wl_fin_ex_lineEdit.text())
        self.thread.wl_stp_ex = float(self.wl_stp_ex_lineEdit.text())
        self.thread.wl_emi_ex = float(self.wl_emi_ex_lineEdit.text())
        self.thread.spex_display = float(self.spex_display_lineEdit.text())
        self.thread.target_wavelength = float(self.target_wavelength_lineEdit.text())
        self.thread.calibrate_wavelength = self.calibrate_wavelength_lineEdit.text()

        #disable interface buttons while measurement is running
        self.align_pushButton.setEnabled(False)
        self.em_meas_pushButton.setEnabled(False)
        self.em_clean_pushButton.setEnabled(False)
        self.ex_clean_pushButton.setEnabled(False)
        self.em_save_pushButton.setEnabled(False)
        self.ex_save_pushButton.setEnabled(False)
        self.em_exit_pushButton.setEnabled(True)
        self.ex_exit_pushButton.setEnabled(True)
        self.move_pushButton.setEnabled(False)
        self.startup_pushButton.setEnabled(False)
        self.calibrate_pushButton.setEnabled(False)

        self.thread.start()

    def graph_clear(self):
        self.graph_utils('clear')

    def exit(self):
        if hasattr(self, "arduino") and self.thread.arduino.is_open:
            self.thread.arduino.close()

        self.close()
        
if __name__ == '__main__':
    app = QtWidgets.QApplication([])
    tela = Spectrofluorimeter()
    tela.show()
    app.exec_()