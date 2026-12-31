# Only normal Android activities from the factory launcher and Settings.
# The pipe carries fixed labels from the guest panel, never command text.
/labtouch | while read action
do
    echo "$action"
    case "$action" in
        LAB_BUTTON_HOME)
            sh /system/bin/am start -a android.intent.action.MAIN -c android.intent.category.HOME ;;
        LAB_BUTTON_MAP)
            sh /system/bin/am start -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n com.mnsoft.navi/.NaviApp ;;
        LAB_BUTTON_MENUS)
            sh /system/bin/am start -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n com.hkmc.system.app.allmenu/.ApplicationMenu ;;
        LAB_BUTTON_SETUP)
            sh /system/bin/am start -a android.settings.SETTINGS -n com.android.settings/.Settings ;;
    esac
done
