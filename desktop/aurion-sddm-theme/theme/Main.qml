/*
    SPDX-License-Identifier: GPL-3.0-or-later

    AURION OS login screen.

    The greeter itself is KDE's Breeze SDDM theme, loaded unchanged: it is
    the login UI Plasma tests (password entry, user list, session choice,
    keyboard layout, virtual keyboard, accessibility, power actions).
    AURION provides the identity through theme.conf (background, colour and
    the idle-screen logo, which Breeze reads through SDDM's "config"
    object) and adds a small logo in the top-left corner, which stays
    visible while the login form is shown. The logo is only an image: it
    takes no input and does not change the greeter's behaviour.
*/

import QtQuick

FocusScope {
    id: root

    Loader {
        id: greeter

        anchors.fill: parent
        focus: true
        source: "file:///usr/share/sddm/themes/breeze/Main.qml"

        onStatusChanged: {
            if (status === Loader.Error) {
                console.error("AURION SDDM theme: cannot load the Breeze greeter; is sddm-theme-breeze installed?");
            }
        }
    }

    Image {
        id: cornerLogo

        anchors {
            top: parent.top
            left: parent.left
            margins: Math.round(parent.height * 0.03)
        }
        height: Math.round(parent.height * 0.04)
        sourceSize.height: height
        fillMode: Image.PreserveAspectFit
        asynchronous: true
        source: config.logo
        opacity: 0.9
        Accessible.name: "AURION OS"
        Accessible.role: Accessible.Graphic
    }
}
