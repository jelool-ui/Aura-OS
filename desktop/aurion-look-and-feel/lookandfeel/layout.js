// SPDX-License-Identifier: GPL-3.0-or-later
// AURION OS default desktop layout (Plasma 6 layout script).
// Applied by plasmashell to new users (no existing panel configuration).
//
//  ┌──────────────────────────────────────────────────────────────┐
//  │                         wallpaper                            │
//  │  ╭────────────────────────────────────────────────────────╮  │
//  │  │ ⟷ spacer   [launcher][tasks…]   spacer ⟷ [tray][clock]▢│  │
//  │  ╰────────────────────────────────────────────────────────╯  │
//  └──────────────────────────────────────────────────────────────┘
// One floating bottom panel; the launcher and the task icons sit between
// two flexible spacers, which Plasma centres on the panel.

var panel = new Panel;
var panelScreen = panel.screen;

panel.location = "bottom";
panel.floating = true;
// Taller than KDE's default (2.5 grid units) for larger touch targets.
panel.height = 2 * Math.ceil(gridUnit * 2.75 / 2);

// Restrict the panel to the width of a 21:9 screen on ultra-wide monitors
// (same rule as KDE's default panel).
const maximumAspectRatio = 21 / 9;
if (panel.formFactor === "horizontal") {
    const geo = screenGeometry(panelScreen);
    const maximumWidth = Math.ceil(geo.height * maximumAspectRatio);
    if (geo.width > maximumWidth) {
        panel.alignment = "center";
        panel.minimumLength = maximumWidth;
        panel.maximumLength = maximumWidth;
    }
}

panel.addWidget("org.kde.plasma.panelspacer");

var launcher = panel.addWidget("org.kde.plasma.kickoff");
launcher.currentConfigGroup = ["General"];
launcher.writeConfig("icon", "aurion-logo");

var tasks = panel.addWidget("org.kde.plasma.icontasks");
tasks.currentConfigGroup = ["General"];
tasks.writeConfig("launchers", "applications:systemsettings.desktop,preferred://filemanager,preferred://browser,applications:org.kde.discover.desktop");

panel.addWidget("org.kde.plasma.panelspacer");

// Input method panel for languages that need one (same list as KDE's
// default panel).
var langIds = ["as", "bn", "bo", "brx", "doi", "gu", "hi", "ja", "kn", "ko", "kok", "ks", "lep", "mai",
               "ml", "mni", "mr", "ne", "or", "pa", "sa", "sat", "sd", "si", "ta", "te", "th", "ur",
               "vi", "zh_CN", "zh_TW"];
if (langIds.indexOf(languageId) != -1) {
    panel.addWidget("org.kde.plasma.kimpanel");
}

panel.addWidget("org.kde.plasma.systemtray");
panel.addWidget("org.kde.plasma.digitalclock");
panel.addWidget("org.kde.plasma.showdesktop");

// AURION wallpaper (light and dark variants follow the colour scheme).
var desktopsArray = desktopsForActivity(currentActivity());
for (var j = 0; j < desktopsArray.length; j++) {
    desktopsArray[j].wallpaperPlugin = "org.kde.image";
    desktopsArray[j].currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    desktopsArray[j].writeConfig("Image", "file:///usr/share/wallpapers/Aurion/");
}
