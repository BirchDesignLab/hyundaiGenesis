#!/system/bin/sh
# Review draft for manual use in an existing Android diagnostic shell.
# Capture stdout on the review computer or a verified USB volume.
# The script opens no output files. Treat the report as private.
# Exit 0 = complete, 1 = incomplete, 2 = unexpected arguments.

if [ "$#" -ne 0 ]; then
    echo "Usage: sh stick-report.sh" >&2
    exit 2
fi

PATH=/system/bin
export PATH
report_status=0

section() {
    heading=$1
    shift
    echo "=== $heading ===" || exit 1
    if ! "$@"; then
        echo "[incomplete: $heading]" || exit 1
        report_status=1
    fi
    echo || exit 1
}

section "Kernel version" cat /proc/version
section "Uptime (seconds)" cat /proc/uptime
section "Memory usage" cat /proc/meminfo
section "Block device sizes (KiB)" cat /proc/partitions
section "Main Android log (up to 200 recent lines)" logcat -b main -t 200 -v time '*:V'

if [ "$report_status" -ne 0 ]; then
    echo "Report incomplete."
    exit 1
fi
echo "Report complete." || exit 1
