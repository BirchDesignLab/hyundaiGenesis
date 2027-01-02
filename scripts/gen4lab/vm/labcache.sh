# The VM's /data is new tmpfs on every boot. Extract only from the
# verified read-only E543 system while Android preloads. Stage outside
# the reader's tree so a late or failed worker leaves normal init intact.
echo LAB_CACHE_START
cd /data/system || exit 1
mkdir sms_hb || exit 1
cd sms_hb || exit 1
bsdtar -xf /system/etc/sxm65h_resources.zip || exit 1
: < fuel/fuel_ref.db || exit 1
mkdir channelart || exit 1
cd channelart || exit 1
bsdtar -xf /system/etc/sxm65h_channelart.zip || exit 1
: < channelart.db || exit 1
cat /sxm.version > resource_status.dat || exit 1
cd .. || exit 1
cat /sxm.version > resource_status.dat || exit 1
cd .. || exit 1
# If the stock service got here first, do not touch its directory.
mkdir /data/data/com.hkmc.media.sxm65h || exit 1
mv sms_hb /data/data/com.hkmc.media.sxm65h/sms_hb || exit 1
echo LAB_CACHE_DONE
