open_navigation() {
    sh /system/bin/am start -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n com.mnsoft.navi/.NaviApp
}

echo LAB_START
ticks="5 15 15 15 15 15"
case "$1" in
    live) ticks="5 15 15 15 15" ;;
    home) ticks="5 15 15 12 15 15 15 15" ;;
esac
for sec in $ticks
do
    sleep $sec
    echo LAB_STATE_$sec
    echo Product=$(getprop ro.build.product)
    echo Zygote=$(getprop init.svc.zygote)
    echo Dipo=$(getprop init.svc.dipod)
    echo MicomDaemon=$(getprop init.svc.micomd)
    echo CanSink=$(getprop init.svc.labcan)
    echo BootPeer=$(getprop init.svc.labboot)
    echo Boot=$(getprop sys.boot_completed)
    echo Qemu=$(getprop ro.kernel.qemu)
    service check SurfaceFlinger
    service check media.audio_policy
    service check package
    service check activity
    case "$sec" in
        12) echo LAB_HOME
            sh /system/bin/am start -a android.intent.action.MAIN -c android.intent.category.HOME ;;
    esac
done
echo LAB_MEDIA_READ
cat /mnt/extsd/BIN/G45/Navi_Version_New.txt
echo
echo LAB_MEDIA_END
echo LAB_LAUNCH
sh /system/bin/pm path com.mnsoft.navi
open_navigation
sleep 12
service check activity
dumpsys window windows
dd if=/dev/graphics/fb0 of=/dev/vport0p1 bs=1600 count=480
echo LAB_DONE
sleep 30
dd if=/dev/graphics/fb0 of=/dev/vport0p1 bs=1600 count=480
echo LAB_LATE
# If Android has returned to its launcher during startup, request the normal
# navigation activity once more. Never interact with a dialog or system UI.
dumpsys window windows | while read line
do
    case "$line" in
        mCurrentFocus=*) echo "$line"
            case "$line" in
                *com.android.launcher/*)
                    if [ "$1" != live ]; then
                        echo LAB_REOPEN
                        open_navigation
                    fi ;;
            esac
            break ;;
    esac
done
sleep 40
dd if=/dev/graphics/fb0 of=/dev/vport0p1 bs=1600 count=480
echo LAB_FINAL
