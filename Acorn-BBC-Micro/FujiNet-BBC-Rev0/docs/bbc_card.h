/*
 * FujiNet-BBC Rev0: the board's firmware contract (pins, register model, bus rules).
 *
 * This header ships with the board (fujinet-hardware, Acorn-BBC-Micro/FujiNet-BBC-Rev0/docs). No firmware exists yet:
 * the RP2354B bridge (for fujinet-nio first) and a classic fujinet-firmware port take their pin map from here.
 * tools/check_nets.py checks the board's netlist against it.
 *
 * The card: J1 takes the 34-way ribbon from a BBC Model B, B+ or Master 128 1MHz bus (an Electron's through an AP5-style
 * add-on); J2 carries the bus on. Every bus line meets a 3.3 V LVC part (5 V-tolerant inputs) before the RP.
 */
#ifndef BBC_CARD_H
#define BBC_CARD_H

/* ---- RP2354B GPIO -------------------------------------------------------------------------------------------- */
/* The bus inputs sit in GPIO0-20: one sio_hw->gpio_in read sees the address, the data and every strobe. */
#define BBC_A0_PIN          0   /* A0-A7 = GP0-7, through a 74LVC245A (always listening) */
#define BBC_D0_PIN          8   /* D0-D7 = GP8-15, through a 74LVC245A: DIR = DRIVE, OE* in hardware (below) */
#define BBC_E_N_PIN        16   /* 1MHzE INVERTED (74LVC1G14 Schmitt): high while 1MHzE is low */
#define BBC_RNW_PIN        17   /* R/W (Schmitt): high = the BBC reads */
#define BBC_PGFC_N_PIN     18   /* NPGFC (Schmitt): low = page &FC (FRED); a raw address decode, it glitches */
#define BBC_PGFD_N_PIN     19   /* NPGFD (Schmitt): low = page &FD (JIM); a raw address decode, it glitches */
#define BBC_RST_N_PIN      20   /* NRST (Schmitt): low = the BBC is in reset (power-up or BREAK); input only */
#define BBC_DRIVE_PIN      21   /* data '245 DIR: 1 = the card drives D0-D7 (4.7k pull-down: listens through reset) */
#define BBC_IRQ_PULL_PIN   22   /* 1 = pull NIRQ low (74LVC2G07 open drain), only with solder jumper JP_IRQ closed */
#define BBC_NMI_PULL_PIN   23   /* 1 = pull NNMI low (74LVC2G07 open drain), only with solder jumper JP_NMI closed */
#define BBC_AUDIO_PIN      24   /* PWM4 A: 1k / 10 nF low-pass, 1 uF DC block, to Analogue In with JP_AUD closed */

/* the S3 link: UART1 with flow control (the link fujinet-nio's FUJIBUS_LINK_UART profile takes) */
#define BBC_LINK_TX_PIN    36   /* UART1 TX  -> S3 IO18 (its RX) */
#define BBC_LINK_RX_PIN    37   /* UART1 RX  <- S3 IO17 (its TX) */
#define BBC_LINK_CTS_PIN   38   /* UART1 CTS <- S3 IO15 (its RTS) */
#define BBC_LINK_RTS_PIN   39   /* UART1 RTS -> S3 IO16 (its CTS) */
/* the classic fujiversal link: the RP's native USB (CDC device) to the S3's USB host on IO19 / IO20 */

#define BBC_DEBUG_TX_PIN   44   /* UART0 TX, test pad (3.3 V) */
#define BBC_DEBUG_RX_PIN   45   /* UART0 RX, test pad */
#define BBC_LED_PIN        47   /* red activity LED, high = on */

/* ---- ESP32-S3 (fujinet-nio's pin map; the fujiversal on-cart S3 map plus the link) ----------------------------- */
#define BBC_S3_SD_MOSI     38   /* microSD in SPI mode */
#define BBC_S3_SD_SCK      39
#define BBC_S3_SD_MISO     40
#define BBC_S3_SD_CS       41
#define BBC_S3_SD_CD       42   /* card detect, 10k pull-up: low = card in */
#define BBC_S3_UART0_TX    43   /* to the CP2102N (console, esptool) */
#define BBC_S3_UART0_RX    44
#define BBC_S3_LINK_TX     17   /* the RP link UART: -> RP GP37 */
#define BBC_S3_LINK_RX     18   /*                   <- RP GP36 */
#define BBC_S3_LINK_RTS    15   /*                   -> RP GP38 (its CTS) */
#define BBC_S3_LINK_CTS    16   /*                   <- RP GP39 (its RTS) */
#define BBC_S3_RP_RUN       4   /* drive low = reset the RP (1k to RUN) */
#define BBC_S3_RP_BOOTSEL   5   /* low through the RP's reset = BOOTSEL (1k to QSPI_SS) */
#define BBC_S3_USB_DM      19   /* the S3's USB, host to the RP's USB (27R at the RP) */
#define BBC_S3_USB_DP      20
#define BBC_S3_BUTTON_A     0   /* BOOT, low = pressed */
#define BBC_S3_BUTTON_B    14   /* 10k pull-up, low = pressed */
#define BBC_S3_LED_WIFI     2   /* green, active low */
#define BBC_S3_LED_BUS      1   /* red, active low */
#define BBC_S3_LED_STRIP   48   /* WS2812B data, through a 74AHCT1G32 to 5 V */

/* ---- register model (firmware's choice; the board decodes nothing itself) ------------------------------------- */
/* The RP decodes all of A0-A7 and the page select by table lookup (no division in the bus path), so only the chosen
 * block answers. The base is set in firmware, no switch. Default &FCD8: inside Acorn's user range &FCC0-&FCFE
 * (AN003 section 6), clear of MAME's 1MHz bus devices (AutoPROM &FCD0/&FCD1/&FCDC, Cisco &FCE8, ...) and of the
 * Electron AP5's Tube at &FCE0-&FCEF. */
#define BBC_FRED_BASE      0xD8 /* &FCD8 */
#define BBC_REG_DATA       0    /* read: next byte from the S3 (pops); write: one byte to the S3 */
#define BBC_REG_STATUS     1    /* read: bit 0 a byte waiting, bit 1 room to write, bit 7 link up; never pops */
#define BBC_REG_CONTROL    2    /* write: bit 0 reset both FIFOs, bit 1 interrupt on data (needs JP_IRQ) */
#define BBC_REG_SPARE      3
/* JIM (&FD00-&FDFF) through the paging register &FCFF (write-only; the BBC keeps a copy at &EE): pages &80-&FF are
 * free for applications (AN003); reserved here for 256-byte sector transfers, one DFS sector a page. */

/* ---- bus rules (AN003 Fig. 1 and section 5; tools/audit/margins.py and bus_logic.py hold the numbers) ---------- */
/* 1. Take an access only if its select (NPGFC / NPGFD) and address were valid at 1MHzE's RISE (E_N falling). The
 *    selects are a raw decode and glitch, and a CPU access that starts while 1MHzE is high is addressed twice: the
 *    partial first E-high is not a cycle. A read that pops (DATA) must pop once, at the real cycle.
 * 2. Read data: drive it (DRIVE high, GP8-15 outputs) within ~150 ns of the rise; the BBC wants it 200 ns before the
 *    fall. The board holds it 36-88 ns past the fall and then lets go in hardware (OE* = DRIVE . E_N delayed by
 *    1k x 56 pF), so keep DRIVE high until at least 100 ns after the fall, then release GP8-15 BEFORE dropping
 *    DRIVE (DRIVE low turns the '245 back to listening, onto the RP's pins).
 * 3. Write data: valid at most 150 ns after the rise, held 50 ns after the fall: sample D0-D7 while E is high and
 *    keep the last sample before the fall (a sample taken after the fall must land within ~40 ns).
 * 4. Never drive while NRST is low; no interrupt until the BBC's software enables it (AN003: IRQs disabled after a
 *    reset). Do not read-modify-write the card's registers (INC &FCD8 reads, then writes the next cycle).
 */

#endif /* BBC_CARD_H */
