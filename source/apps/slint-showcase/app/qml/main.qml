// SPDX-License-Identifier: MIT
// Nothing to see here: host/screen.c draws the app over this window. This file only passes touches on.
import QtQuick 2.0

Item {
    id: plane
    width: 768; height: 1024
    property int placeX: 0
    property int placeY: 0
    property int placeWidth: 0
    property int placeHeight: 0
    signal touched(int kind, int x, int y)      // 0 released, 1 pressed, 2 moved, 3 taken away

    MouseArea {
        x: plane.placeX; y: plane.placeY
        width: plane.placeWidth; height: plane.placeHeight
        onPressed: plane.touched(1, plane.placeX + mouse.x, plane.placeY + mouse.y)
        onPositionChanged: plane.touched(2, plane.placeX + mouse.x, plane.placeY + mouse.y)
        onReleased: plane.touched(0, plane.placeX + mouse.x, plane.placeY + mouse.y)
        onCanceled: plane.touched(3, 0, 0)
    }
}
