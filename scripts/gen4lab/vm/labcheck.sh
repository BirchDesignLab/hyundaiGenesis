open_navigation() {
    sh /system/bin/am start -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n com.mnsoft.navi/.NaviApp
}

echo LAB_START
ticks="5 15 15 15 15 15"
case "$1" in
    home) ticks="5 15 15 12 15 15 15 15" ;;
    live) ticks="5 15 10 5 5 5 5 5 5 5 5 5 5" ;;
esac
for sec in $ticks
do
    sleep $sec
    echo LAB_STATE_$sec
    echo LAB_DALVIK_MODE=$(getprop dalvik.vm.execution-mode)
    case "$(getprop dalvik.vm.extra-opts)" in
        -Xjitthreshold:20) echo LAB_JIT_THRESHOLD_20 ;;
    esac
    echo Product=$(getprop ro.build.product)
    echo TimeZone=$(getprop persist.sys.timezone)
    echo Zygote=$(getprop init.svc.zygote)
    echo Dipo=$(getprop init.svc.dipod)
    echo MicomDaemon=$(getprop init.svc.micomd)
    echo CanSink=$(getprop init.svc.labcan)
    echo BootPeer=$(getprop init.svc.labboot)
    boot=$(getprop sys.boot_completed)
    echo Boot=$boot
    echo Qemu=$(getprop ro.kernel.qemu)
    service check SurfaceFlinger
    service check media.audio_policy
    service check package
    service check activity
    # The old Android shell has case, but no working [ command.
    case "$1:$boot" in
        live:1)
            # Give pending startup receivers and G45's background service a turn.
            echo LAB_BOOT_READY
            sleep 12
            break ;;
    esac
    case "$sec" in
        12) echo LAB_HOME
            sh /system/bin/am start -a android.intent.action.MAIN -c android.intent.category.HOME ;;
    esac
done
case "$1:$(getprop sys.boot_completed)" in
    live:1) ;;
    live:*) echo LAB_BOOT_TIMEOUT
            exit 1 ;;
esac
echo LAB_MEDIA_READ
cat /mnt/extsd/BIN/G45/Navi_Version_New.txt
echo
echo LAB_MEDIA_END
# Android opens its own Home and starts G45's preview service. In this
# mode leave the display alone, including any menu the user has opened.
case "$1:$2" in
    live:home) echo LAB_STAY_HOME ;;
    *) echo LAB_LAUNCH
       sh /system/bin/pm path com.mnsoft.navi
       open_navigation ;;
esac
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
                    case "$1" in
                        live) ;;
                        *) echo LAB_REOPEN
                           open_navigation ;;
                    esac ;;
            esac
            break ;;
    esac
done
sleep 40
dd if=/dev/graphics/fb0 of=/dev/vport0p1 bs=1600 count=480
echo LAB_FINAL
