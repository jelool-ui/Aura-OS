/*
 * SPDX-License-Identifier: GPL-3.0-or-later
 *
 * AURION OS page of the Plasma Welcome Center: dark or light AURION global
 * theme, applied with plasma-apply-lookandfeel (package aurion-look-and-feel).
 */

pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts

import org.kde.kirigami as Kirigami

import org.kde.plasma.welcome as Welcome

Welcome.Page {
    id: page

    readonly property bool french: Qt.locale().name.startsWith("fr")
    readonly property string lookAndFeelDir: "/usr/share/plasma/look-and-feel/"
    // Global theme in use, read from kdeglobals ("" until known).
    property string current: ""
    property string status: ""

    function tr(english: string, french: string): string {
        return page.french ? french : english;
    }

    function refresh() {
        Welcome.Utils.runCommand("kreadconfig6 --file kdeglobals --group KDE --key LookAndFeelPackage",
            (returnStatus, outputText) => {
                page.current = returnStatus === 0 ? outputText.trim() : "";
            });
    }

    function apply(theme: string, name: string) {
        page.status = page.tr("Applying %1…", "Application de %1…").arg(name);
        Welcome.Utils.runCommand("plasma-apply-lookandfeel --apply " + theme, (returnStatus, outputText) => {
            page.status = returnStatus === 0
                ? page.tr("%1 is now in use.", "%1 est maintenant utilisé.").arg(name)
                : page.tr("%1 could not be applied: %2", "Impossible d'appliquer %1 : %2").arg(name).arg(outputText.trim());
            page.refresh();
        });
    }

    heading: tr("Appearance", "Apparence")
    description: tr("Choose the look of your desktop. You can change it at any time in System Settings, Colours & Themes.",
                    "Choisissez l'apparence de votre bureau. Vous pourrez la changer à tout moment dans Configuration du système, Couleurs et thèmes.")

    Component.onCompleted: refresh()

    ColumnLayout {
        anchors.centerIn: parent
        width: Math.min(parent.width, Kirigami.Units.gridUnit * 40)
        spacing: Kirigami.Units.largeSpacing * 2

        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: Kirigami.Units.largeSpacing * 3

            Repeater {
                model: [
                    { theme: "org.aurion.desktop", name: page.tr("AURION Dark", "AURION sombre") },
                    { theme: "org.aurion.light.desktop", name: page.tr("AURION Light", "AURION clair") }
                ]

                delegate: QQC2.ItemDelegate {
                    id: card

                    required property var modelData
                    readonly property bool selected: page.current === modelData.theme

                    Layout.preferredWidth: Kirigami.Units.gridUnit * 16
                    highlighted: selected
                    onClicked: page.apply(modelData.theme, modelData.name)

                    Accessible.name: modelData.name

                    contentItem: ColumnLayout {
                        spacing: Kirigami.Units.smallSpacing

                        Image {
                            Layout.fillWidth: true
                            Layout.preferredHeight: width * 338 / 600
                            source: "file:" + page.lookAndFeelDir + card.modelData.theme + "/contents/previews/preview.png"
                            fillMode: Image.PreserveAspectFit
                            smooth: true
                        }

                        Kirigami.Heading {
                            Layout.alignment: Qt.AlignHCenter
                            level: 3
                            text: card.modelData.name
                            color: card.highlighted ? Kirigami.Theme.highlightedTextColor : Kirigami.Theme.textColor
                        }

                        QQC2.Label {
                            Layout.alignment: Qt.AlignHCenter
                            visible: card.selected
                            text: page.tr("In use", "Utilisé")
                            font.bold: true
                            color: Kirigami.Theme.highlightedTextColor
                        }
                    }
                }
            }
        }

        QQC2.Label {
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            visible: text.length > 0
            text: page.status
        }
    }
}
