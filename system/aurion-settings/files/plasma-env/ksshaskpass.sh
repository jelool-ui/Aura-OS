# SPDX-License-Identifier: GPL-3.0-or-later
# shellcheck shell=sh
# Sourced by the Plasma session: use KDE's dialog for SSH passphrases when it
# is installed (ksshaskpass is recommended, not required).
if [ -x /usr/bin/ksshaskpass ]; then
    export SSH_ASKPASS=/usr/bin/ksshaskpass
    export SSH_ASKPASS_REQUIRE=prefer
fi
