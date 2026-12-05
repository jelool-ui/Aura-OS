/*
 * SPDX-License-Identifier: GPL-3.0-or-later
 *
 * AURION OS page of the Plasma Welcome Center: where updates come from, and
 * the applications to manage software and browse the web.
 */

pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts

import org.kde.kirigami as Kirigami

import org.kde.plasma.welcome as Welcome

Welcome.Page {
    id: page

    readonly property bool french: Qt.locale().name.startsWith("fr")

    function tr(english: string, french: string): string {
        return page.french ? french : english;
    }

    heading: tr("Updates and software", "Mises à jour et logiciels")
    description: tr("Discover installs applications and keeps the whole system up to date. Updates come from three signed sources: Ubuntu (base system and security fixes), the AURION OS archive (AURION OS packages) and Mozilla (Firefox).",
                    "Discover installe les applications et garde tout le système à jour. Les mises à jour viennent de trois sources signées : Ubuntu (système de base et correctifs de sécurité), le dépôt AURION OS (paquets AURION OS) et Mozilla (Firefox).")

    RowLayout {
        anchors.centerIn: parent
        spacing: Kirigami.Units.gridUnit * 3

        Repeater {
            model: ["org.kde.discover", "firefox"]

            delegate: Welcome.ApplicationIcon {
                id: icon

                required property string modelData

                Layout.alignment: Qt.AlignTop
                visible: info.exists
                application: Welcome.ApplicationInfo {
                    id: info
                    desktopName: icon.modelData
                }
                size: Kirigami.Units.gridUnit * 6
            }
        }
    }
}
