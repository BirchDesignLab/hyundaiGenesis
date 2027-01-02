# Only the disposable ARM guest has this private mount and output port.
# Use transaction metadata only. Never collect Parcel data or buffer contents.
cd /labdebug/tracing || exit 1
echo global > trace_clock || exit 1
echo 1 > events/binder/binder_transaction/enable || exit 1
echo 1 > events/binder/binder_transaction_received/enable || exit 1
if echo 'sig == 11 || sig == 7 || sig == 6' > events/signal/signal_generate/filter &&
    echo 1 > events/signal/signal_generate/enable
then
    echo LAB_BINDER_SIGNALS
fi
echo LAB_BINDER_TRACE_START
cat trace_pipe > /dev/vport0p6
echo 0 > events/signal/signal_generate/enable
echo 0 > events/binder/binder_transaction_received/enable
echo 0 > events/binder/binder_transaction/enable
echo LAB_BINDER_TRACE_STOP
