"""
ui/panels/radar_panel.py
"""

from PyQt5.QtWidgets import QGroupBox, QVBoxLayout, QTreeWidget, QTreeWidgetItem


class RadarPanel(QGroupBox):

    def __init__(self):
        super().__init__("RADAR (RAKİP İHALAR)")
        layout = QVBoxLayout(self)
        self.table = QTreeWidget()
        self.table.setHeaderLabels(["ID", "ENLEM", "BOYLAM", "İRTİFA", "HIZ"])
        self.table.setColumnWidth(0, 35)
        self.table.setColumnWidth(1, 85)
        self.table.setColumnWidth(2, 85)
        self.table.setColumnWidth(3, 55)
        self.table.setColumnWidth(4, 50)
        layout.addWidget(self.table)

    def refresh(self, rivals: list):
        self.table.clear()
        for uav in rivals:
            QTreeWidgetItem(self.table, [
                str(uav.get("takim_numarasi", "?")),
                f"{uav.get('iha_enlem', 0):.5f}",
                f"{uav.get('iha_boylam', 0):.5f}",
                f"{uav.get('iha_irtifa', 0):.1f}m",
                f"{uav.get('iha_hizi', 0):.1f}",
            ])