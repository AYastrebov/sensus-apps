// SPDX-License-Identifier: MIT
import QtQuick 2.0

Rectangle {
    id: button
    property string label
    property color base
    signal tapped()

    width: 300
    height: 110
    radius: 12
    color: area.pressed ? Qt.darker(base, 1.4) : base

    Text {
        anchors.centerIn: parent
        text: button.label
        color: "#ffffff"
        font.pixelSize: button.height * 0.4
    }
    MouseArea { id: area; anchors.fill: parent; onClicked: button.tapped() }
}
