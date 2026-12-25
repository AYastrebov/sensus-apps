// SPDX-License-Identifier: MIT
// Stopwatch. The unit has Qt 5.1: QtQuick 2.0 and ES5 JavaScript only.
// The window covers the whole screen and is see-through; host/host.cpp says which part of it is ours.
import QtQuick 2.0

Item {
    id: root
    width: 768
    height: 1024

    // set by the host
    property int placeX: 0
    property int placeY: 0
    property int placeWidth: 0
    property int placeHeight: 0
    property int banner: 0                  // the height above the place where the unit takes the touches
    property int full: 0
    property int tick: 0                    // milliseconds, wraps around: use differences only
    signal wantsFullScreen()

    property bool running: false
    property int lastTick: 0
    property double elapsed: 0
    property double lapStart: 0
    property int lapCount: 0
    property string clockText: format(elapsed)
    property bool asking: false             // the first tap on Reset asks, the second one does it
    property int askedAt: 0

    onTickChanged: count()

    function count() {
        if (running) elapsed += (tick - lastTick) | 0;
        if (asking && ((tick - askedAt) | 0) > 3000) asking = false;
        lastTick = tick;
    }
    function startOrStop() { count(); asking = false; running = !running; }
    function lapOrReset() {
        if (running) {
            lapCount += 1;
            laps.insert(0, { number: lapCount, lap: format(elapsed - lapStart), total: format(elapsed) });
            lapStart = elapsed;
            if (laps.count > 99) laps.remove(99);
        } else if (!asking) {
            if (elapsed > 0) { askedAt = tick; asking = true; }
        } else if (((tick - askedAt) | 0) > 400) {          // a tap meant for Lap, or a double tap, wipes nothing
            asking = false;
            elapsed = 0; lapStart = 0; lapCount = 0; laps.clear();
        }
    }
    function two(n) { return (n < 10 ? "0" : "") + n; }
    function format(ms) {
        var hours = Math.floor(ms / 3600000);
        return (hours ? hours + ":" : "") + two(Math.floor(ms / 60000) % 60) + ":" + two(Math.floor(ms / 1000) % 60)
             + "." + two(Math.floor(ms / 10) % 100);
    }

    ListModel { id: laps }

    Rectangle {
        x: root.placeX; y: root.placeY - root.banner
        width: root.placeWidth; height: root.banner
        visible: root.banner > 0
        color: "#181818"
        Image { id: logo; x: 28; anchors.bottom: parent.bottom; anchors.bottomMargin: 14; source: "logo.png" }
        Column {
            anchors.left: logo.right
            anchors.leftMargin: 20
            anchors.verticalCenter: logo.verticalCenter
            Text { text: "Stopwatch"; color: "#ffffff"; font.pixelSize: 44 }
            Text {
                text: root.running ? "Running" : root.elapsed > 0 ? "Stopped" : "Ready"
                color: "#a0a0a0"
                font.pixelSize: 24
            }
        }
    }

    Rectangle {
        x: root.placeX; y: root.placeY
        width: root.placeWidth; height: root.placeHeight
        color: "#181818"
        clip: true

        // one cell per character, so that the digits stand still
        Row {
            id: clock
            property int size: root.clockText.length > 8 ? 112 : 144
            anchors.horizontalCenter: parent.horizontalCenter
            y: root.full ? 50 : 14
            height: 170
            Repeater {
                model: root.clockText.length
                Item {
                    property string character: root.clockText.charAt(index)
                    width: clock.size * (character === ":" || character === "." ? 0.32 : 0.6)
                    height: clock.height
                    Text {
                        anchors.centerIn: parent
                        text: parent.character
                        color: root.running ? "#ff7800" : "#ffffff"
                        font.pixelSize: clock.size
                    }
                }
            }
        }

        Row {
            id: buttons
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: clock.bottom
            anchors.topMargin: root.full ? 30 : 6
            spacing: 32
            Button {
                objectName: "startStop"
                label: root.running ? "Stop" : "Start"
                base: root.running ? "#a83232" : "#1f7f48"
                onTapped: root.startOrStop()
            }
            Button {
                objectName: "lapReset"
                label: root.running ? "Lap" : root.asking ? "Sure?" : "Reset"
                base: root.asking ? "#a83232" : "#404040"
                onTapped: root.lapOrReset()
            }
        }

        // the open tile has room for the last lap only
        Item {
            visible: !root.full
            anchors.top: buttons.bottom
            anchors.bottom: parent.bottom
            anchors.left: buttons.left
            anchors.right: buttons.right
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: laps.count ? "Lap " + root.lapCount + "   " + laps.get(0).lap : ""
                color: "#c0c0c0"
                font.pixelSize: 30
            }
            Button {
                objectName: "fullScreen"
                anchors.verticalCenter: parent.verticalCenter
                anchors.right: parent.right
                height: 72
                label: "Full screen"
                base: "#303030"
                onTapped: root.wantsFullScreen()
            }
        }

        ListView {
            visible: root.full
            anchors.top: buttons.bottom
            anchors.topMargin: 30
            anchors.bottom: parent.bottom
            anchors.left: buttons.left
            anchors.right: buttons.right
            clip: true
            model: laps
            delegate: Item {
                width: ListView.view.width
                height: 56
                Text { text: "Lap " + number; color: "#a0a0a0"; font.pixelSize: 32 }
                Text { x: 210; text: lap; color: "#ffffff"; font.pixelSize: 32 }
                Text { anchors.right: parent.right; text: total; color: "#a0a0a0"; font.pixelSize: 32 }
            }
        }
    }
}
