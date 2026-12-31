# Present the card during cold boot. A late insertion triggers the stock
# SD monitor's removal/reinsert dialogue and a power reset.
sleep 8
echo LAB_VOLD
vdc volume list
vdc volume mount /mnt/extsd
sleep 2
vdc volume list
cat /proc/mounts
echo LAB_VOLD_END
