echo LAB_START
ticks="5 15 15 15 15 15"
case "$1" in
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
sh /system/bin/am start -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n com.mnsoft.navi/.NaviApp
sleep 12
service check activity
dumpsys window windows
dd if=/dev/graphics/fb0 of=/dev/vport0p1 bs=1600 count=480
echo LAB_DONE
sleep 30
dd if=/dev/graphics/fb0 of=/dev/vport0p1 bs=1600 count=480
echo LAB_LATE
sleep 40
dd if=/dev/graphics/fb0 of=/dev/vport0p1 bs=1600 count=480
echo LAB_FINAL
