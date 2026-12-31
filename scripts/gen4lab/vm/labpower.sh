# RAM-only cold boot. The virtual board has no persistent hibernation device.
# Use the guest's own suspend and resume protocol to transition its services.
echo LAB_SUSPEND
/system/bin/resume_util fbctl 0 || exit 1
echo LAB_RESUME
/system/bin/resume_util fbctl 1 || exit 1
echo LAB_RESUMED
