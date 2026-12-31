sleep 54
echo LAB_VOLD
vdc volume list
vdc volume mount /mnt/extsd
sleep 2
vdc volume list
cat /proc/mounts
echo LAB_VOLD_END
