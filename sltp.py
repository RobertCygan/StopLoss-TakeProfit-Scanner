# Skaner SL/TP na BitGet jako GUI (PyQt5)
# Wymaga: pip install PyQt5 requests pandas matplotlib

import sys
import requests
import pandas as pd
from PyQt5 import QtWidgets, QtCore, QtGui
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

DEPTH_LEVELS = 200
REFRESH_INTERVAL = 15000  # co 15 sekund (ms)

class SLTPSkaner(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Skaner SL/TP – BitGet")
        self.setGeometry(200, 200, 1000, 700)
        self.setStyleSheet("background-color: white; color: white;")

        self.symbol_selector = QtWidgets.QComboBox()
        self.symbol_selector.addItems(["BTCUSDT", "ETHUSDT", "SOLUSDT", "ADAUSDT", "XRPUSDT", "BNBUSDT"])
        self.symbol_selector.currentTextChanged.connect(self.update_symbol)
        self.symbol_selector.setStyleSheet("background-color: white; color: black;")

        self.row_count_selector = QtWidgets.QComboBox()
        self.row_count_selector.addItems(["10", "20", "50", "100"])
        self.row_count_selector.currentTextChanged.connect(self.update_data)
        self.row_count_selector.setStyleSheet("background-color: white; color: black;")

        selector_layout = QtWidgets.QHBoxLayout()
        selector_layout.addWidget(self.symbol_selector)
        selector_layout.addWidget(QtWidgets.QLabel("Liczba wierszy:", self))
        selector_layout.addWidget(self.row_count_selector)

        self.table = QtWidgets.QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["Cena", "Ilość", "Wartość", "Typ"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setSortingEnabled(True)
        self.table.setStyleSheet("background-color: white; color: white; selection-background-color: #003366;")
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.table.horizontalHeader().setStyleSheet("QHeaderView::section { background-color: black; color: white; }")
        self.table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)

        self.export_button = QtWidgets.QPushButton("Zapisz do CSV")
        self.export_button.clicked.connect(self.export_to_csv)

        self.figure = Figure()
        self.canvas = FigureCanvas(self.figure)

        self.splitter = QtWidgets.QSplitter(QtCore.Qt.Vertical)
        self.splitter.addWidget(self.table)
        self.splitter.addWidget(self.canvas)
        self.splitter.setSizes([500, 200])

        layout = QtWidgets.QVBoxLayout()
        layout.addLayout(selector_layout)
        layout.addWidget(self.splitter)
        layout.addWidget(self.export_button)
        self.setLayout(layout)

        self.current_symbol = self.symbol_selector.currentText()
        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.update_data)
        self.timer.start(REFRESH_INTERVAL)

        self.update_data()

    def get_orderbook(self):
        url = f"https://api.bitget.com/api/v2/spot/market/orderbook?symbol={self.current_symbol}&limit={DEPTH_LEVELS}"
        try:
            response = requests.get(url)
            data = response.json()
            bids = data["data"]["bids"]
            asks = data["data"]["asks"]
            if not bids or not asks:
                return [], [], 0.0
            mid_price = (float(asks[0][0]) + float(bids[0][0])) / 2
            return bids, asks, mid_price
        except:
            return [], [], 0.0

    def analyze_book(self, book, side):
        df = pd.DataFrame(book, columns=["price", "quantity"])
        df["price"] = df["price"].astype(float)
        df["quantity"] = df["quantity"].astype(float)
        df["value"] = df["price"] * df["quantity"]
        df["type"] = side
        return df

    def update_symbol(self, symbol):
        self.current_symbol = symbol
        self.update_data()

    def update_data(self):
        bids, asks, mid_price = self.get_orderbook()
        if not bids or not asks or mid_price == 0.0:
            return

        df_bids = self.analyze_book(bids, "buy")
        df_asks = self.analyze_book(asks, "sell")

        df_bids = df_bids[df_bids["price"] >= mid_price * 0.5]
        df_asks = df_asks[df_asks["price"] <= mid_price * 1.5]

        self.full_df = pd.concat([df_bids, df_asks])

        try:
            count = int(self.row_count_selector.currentText())
        except:
            count = 10
        count += 1

        top = self.full_df.sort_values("price").reset_index(drop=True)
        mid_index = (len(top) // 2)

        if len(top) < count:
            selected = top
        else:
            start = max(0, mid_index - count // 2)
            end = start + count
            selected = top.iloc[start:end]

        min_qty, max_qty = selected["quantity"].min(), selected["quantity"].max()
        min_val, max_val = selected["value"].min(), selected["value"].max()

        def color_scale(val, min_val, max_val):
            if max_val == min_val:
                return QtGui.QColor("#FFA500")  # pomarańczowy neutralny
            ratio = (val - min_val) / (max_val - min_val)
            if ratio <= 0.5:
                r = int(255 * (ratio * 2))
                g = 165 + int((1 - ratio * 2) * 90)
            else:
                r = 255
                g = int(165 - (ratio - 0.5) * 2 * 165)
            return QtGui.QColor(r, g, 0)

        self.table.setRowCount(len(selected))
        for row, (_, r) in enumerate(selected.iterrows()):
            formatted_price = f"{r['price']:.0f}" if self.current_symbol in ["BTCUSDT", "ETHUSDT"] else f"{r['price']:.4f}"
            fields = [formatted_price, f"{r['quantity']:.4f}", f"{r['value']:.2f}", r['type'].capitalize()]
            for col, val in enumerate(fields):
                item = QtWidgets.QTableWidgetItem(val)
                item.setTextAlignment(QtCore.Qt.AlignCenter)

                if col in [0, 1, 2]:
                    item.setForeground(QtGui.QColor("black"))

                if col == 0 and row == count // 2:
                    item.setBackground(QtGui.QColor("yellow"))

                if col == 3:
                    if r['type'] == "buy":
                        item.setForeground(QtGui.QColor("lime"))
                    elif r['type'] == "sell":
                        item.setForeground(QtGui.QColor("red"))

                if col == 1:
                    item.setBackground(color_scale(r["quantity"], min_qty, max_qty))
                if col == 2:
                    item.setBackground(color_scale(r["value"], min_val, max_val))

                self.table.setItem(row, col, item)

        self.update_plot(selected)

    def update_plot(self, df):
        self.figure.clear()
        ax = self.figure.add_subplot(111)
        ax.bar(df['price'].astype(str), df['value'], color='cyan')
        ax.set_title("Wartość zleceń wg ceny")
        ax.set_xlabel("Cena")
        ax.set_ylabel("Wartość")
        ax.tick_params(axis='x', rotation=45)
        self.figure.subplots_adjust(bottom=0.3)
        self.canvas.draw()

    def export_to_csv(self):
        if hasattr(self, 'full_df'):
            filename, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Zapisz do pliku CSV", f"{self.current_symbol}_orderbook.csv", "CSV Files (*.csv)")
            if filename:
                self.full_df.to_csv(filename, index=False)

if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    window = SLTPSkaner()
    window.show()
    sys.exit(app.exec_())
