# -*- coding: utf-8 -*-

"""
    Author: Marcelo Meira Faleiros
    State University of Campinas, Brazil

    Revision - 03/12/26
"""

import serial
import serial.tools.list_ports
from PyQt5 import QtWidgets, uic
import pyqtgraph as pg
import numpy as np
import keyboard
import time
from toast_file import Toast

'''
class Worker(Qthread):
    signal = pyqtSignal(object)
    finished = pyqtSignal()
'''

class Spectrofluorimeter(QtWidgets.QMainWindow):
    
    '''
    Arduino Nano
    código arduino spex_ads1115_template  

    '''
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        uic.loadUi('fluorimeter_interface.ui', self)

        self.steps_per_nm = 500

        self.listar_portas_seriais()

        self.algn_exc_wl_lineEdit.setText("300")
        self.algn_emi_wl_lineEdit.setText("400.00")        
        self.wl_ini_em_lineEdit.setText("400.00")
        self.wl_fin_em_lineEdit.setText("700.00")
        self.wl_stp_em_lineEdit.setText("1")
        self.wl_exc_em_lineEdit.setText("300")
        self.wl_ini_ex_lineEdit.setText("200")
        self.wl_fin_ex_lineEdit.setText("400")
        self.wl_stp_ex_lineEdit.setText("2")
        self.wl_emi_ex_lineEdit.setText("550")
        self.spex_display_lineEdit.setText("400.00")
        self.target_wavelength_lineEdit.setText("410.00")
        self.calibrate_wavelength_lineEdit.setText("")
                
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

    def listar_portas_seriais(self):
        self.comboBox.clear()
        portas = serial.tools.list_ports.comports()
        for porta in portas:
            self.comboBox.addItem(porta.device)

    def save(self):
        file_data, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Salvar espectro", "", "CSV (*.csv);;TXT (*.txt)"
        )

        if file_data:
            data = np.column_stack((self.wl_array, self.pl_array))
            np.savetxt(
                file_data,
                data,
                delimiter=",",
                header="Wavelength,Intensity",
                comments=""
            )

    def wl_calibrate(self):
        self.spex_display = float(self.calibrate_wavelength_lineEdit.text())

    def inst_startup(self): 
        comm_port = self.comboBox.currentText()   
        self.arduino = serial.Serial(       
            port=comm_port,
            baudrate=115200,
            timeout=0.1
        )
        # Aguarda inicialização do Arduino
        if self.arduino.is_open:
            self.toast("Arduino inicializado", 2000)
        else:
            self.toast("Aguarde: arduino inicializando", 2000)
        # Calibração inicial do espectrômetro
        self.spex_display = float(self.spex_display_lineEdit.text())

    def gaussian(self, x, A=1, mu=0, sigma=1):
        return A * np.exp(-((np.array(x) - mu)**2) / (2 * sigma**2))

    def ramdon_float(self):        
        return round(np.random.rand(), 2)
        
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

    def acquition(self):
        #intTime = integration time
        #average = 
        #self.arduino.write(f'meas, {average}, {intTime}\r\n'.encode())
        #self.acquisition_busy(intTime)
        pass

    def sample_alignment(self):
        self.arduino.reset_input_buffer()
        #1 - graph startup
        self.graph_utils('start', 'align')       
        #2 - emission wavelength
        target = float(self.algn_emi_wl_lineEdit.text())
        #serial arduino command to send monochromator to target
        self.mono_control(target)
        self.spex_display = target
        #4 - acquire data from electronics
        t = 0
        while True:
            if keyboard.is_pressed('Escape'):
                break            
            y = self.ramdon_float()
            self.wl_array.append(t)
            self.pl_array.append(y)
            self.dataset.setData(self.wl_array, self.pl_array, pen=None, symbol='x')
            pg.Qt.QtWidgets.QApplication.processEvents()
            time.sleep(0.3)
            t += 1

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

    def mono_control(self, target):
        steps = int((target - self.spex_display) * self.steps_per_nm)
        self.arduino.write(f'move, {steps}\r\n'.encode())
        self.motor_busy(5 + abs(steps)*0.005)
        self.spex_display = target
        
    def move_to_target(self):
        try:
            wavelength = float(self.target_wavelength_lineEdit.text())
            self.mono_control(wavelength)
        except ValueError:
            print("Comprimento de onda inválido.")

    def emission_spectrum(self):
        self.arduino.reset_input_buffer()
        self.graph_utils('start', 'spec')        
        
        self.ini_emi_wl = float(self.wl_ini_em_lineEdit.text())
        self.fin_emi_wl = float(self.wl_fin_em_lineEdit.text())
        self.stp_emi_wl = float(self.wl_stp_em_lineEdit.text())

        mu_gaussiana = (self.fin_emi_wl + self.ini_emi_wl)/2

        x_array = np.arange(self.ini_emi_wl, (self.fin_emi_wl+self.stp_emi_wl), self.stp_emi_wl)
        y_array = self.gaussian(x_array, A=100, mu=mu_gaussiana, sigma=20)
        
        for x in x_array:
            if keyboard.is_pressed('Escape'):
                break
            self.mono_control(x)
            while not self.motor_busy:
                time.sleep(0.01)
            y = y_array[np.where(x_array == x)[0][0]]                
            self.wl_array.append(x)
            self.pl_array.append(y)
            self.dataset.setData(self.wl_array, self.pl_array, pen=None, symbol='o')

            pg.Qt.QtWidgets.QApplication.processEvents()

    def graph_clear(self):
        self.graph_utils('clear')

    def exit(self):
        if hasattr(self, "arduino") and self.arduino.is_open:
            self.arduino.close()

        self.close()
        
if __name__ == '__main__':
    app = QtWidgets.QApplication([])
    tela = Spectrofluorimeter()
    tela.show()
    app.exec_()