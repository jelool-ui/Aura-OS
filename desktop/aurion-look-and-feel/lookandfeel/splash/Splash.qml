/*
    SPDX-License-Identifier: GPL-3.0-or-later

    AURION OS session splash (KSplash), shown while Plasma starts.
    ksplashqml sets "stage" from 1 to 6 as the session loads; the logo fades
    in at stage 2 and the busy indicator fades out at stage 5, like Breeze.
*/

import QtQuick
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PlasmaComponents3

Rectangle {
    id: root

    property int stage

    // night-900 from branding/palette/aurion-colors.json
    color: "#070D1A"

    onStageChanged: {
        if (stage == 2) {
            introAnimation.running = true;
        } else if (stage == 5) {
            introAnimation.target = busyIndicator;
            introAnimation.from = 1;
            introAnimation.to = 0;
            introAnimation.running = true;
        }
    }

    Item {
        id: content

        anchors.fill: parent
        opacity: 0

        Image {
            id: logo

            readonly property real logoWidth: Kirigami.Units.gridUnit * 20

            anchors.centerIn: parent
            asynchronous: true
            source: "images/aurion-logo-on-dark.svg"
            sourceSize.width: logoWidth
            fillMode: Image.PreserveAspectFit
            Accessible.name: "AURION OS"
            Accessible.role: Accessible.Graphic
        }

        PlasmaComponents3.BusyIndicator {
            id: busyIndicator

            // In the middle of the space below the logo.
            y: parent.height - (parent.height - logo.y) / 2 - height / 2
            anchors.horizontalCenter: parent.horizontalCenter
            implicitWidth: Kirigami.Units.gridUnit * 2
            implicitHeight: Kirigami.Units.gridUnit * 2
            running: true
        }

        Text {
            anchors {
                bottom: parent.bottom
                right: parent.right
                margins: Kirigami.Units.gridUnit
            }
            // gray-300 from the palette (10:1 contrast on night-900)
            color: "#B8C1CF"
            text: "A new generation of computing."
            Accessible.name: text
            Accessible.role: Accessible.StaticText
        }
    }

    OpacityAnimator {
        id: introAnimation

        running: false
        target: content
        from: 0
        to: 1
        duration: Kirigami.Units.veryLongDuration * 2
        easing.type: Easing.InOutQuad
    }
}
