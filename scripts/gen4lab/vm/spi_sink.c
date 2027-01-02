/* Drain submicomd's simulated SPI output. The virtual board has no
 * attached telematics equipment. Never acknowledge or forward a packet. */
#include "guest_port.h"

void _start(void) {
    int fd = guest_port(SECONDARY);
    NOTE("LAB_SPI_CONNECTED");
    unsigned char discard[1024];
    if (read(fd, discard, sizeof(discard)) <= 0) _exit(3);
    NOTE("LAB_SPI_READ");
    while (read(fd, discard, sizeof(discard)) > 0) {}
    _exit(3);
}
