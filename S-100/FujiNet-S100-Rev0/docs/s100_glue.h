/* s100_glue.h -- the card's decode and wait-state logic as equations, the model
 * test_glue checks and the board's 74HCT parts implement.
 *
 *   PIPE   = (sINP | sOUT) & !sINTA & A2-A7 == pipe DIP
 *   SIO    = (sINP | sOUT) & !sINTA & A2-A7 == SIO DIP & SIO_EN
 *   FDC    = (sINP | sOUT) & !sINTA & A2-A7 == 000010b & FDC_EN
 *   PAGE   = sMEMR & !sINTA & ((ROM_ON & A8-A15 == page DIP) | POJ_ARMED)
 *   DECODE = PIPE | SIO | FDC | PAGE; the block code favors FDC, then PIPE, then SIO
 *   ARM    : D-flip-flop, D=1, clocked by pSYNC rising, cleared by /WAIT_CLR or RESET*
 *   PRDY*  = !(ARM & DECODE), open collector; WAITQ = ARM & DECODE
 *   DI_OE  = DECODE & pDBIN & (sINP | sMEMR)
 *   PHANTOM* = !(PAGE & PH_EN), open collector
 * The RP acts on WAITQ only after it has seen pSYNC rise and fall, so a decode
 * glitch while the address changes is never serviced.
 */
#ifndef S100_GLUE_H
#define S100_GLUE_H

#include <stdbool.h>
#include <stdint.h>

#include "s100_card.h"

typedef struct {
    bool sinp, sout, smemr, sinta;
    uint16_t addr;
} glue_cycle_t;

typedef struct {
    uint8_t pipe_base, sio_base, page;
    bool sio_en, fdc_en, rom_on, poj_armed, ph_en;
} glue_cfg_t;

typedef struct {
    bool decode;
    uint8_t blk;
    bool phantom;
} glue_out_t;

static inline glue_out_t glue_decode(const glue_cfg_t *cfg, const glue_cycle_t *cyc)
{
    glue_out_t out = {false, 0, false};
    bool is_io = (cyc->sinp || cyc->sout) && !cyc->sinta;
    uint8_t blk4 = (uint8_t)(cyc->addr & 0xFC);
    bool pipe = is_io && blk4 == (cfg->pipe_base & 0xFC);
    bool sio = is_io && cfg->sio_en && blk4 == (cfg->sio_base & 0xFC);
    bool fdc = is_io && cfg->fdc_en && blk4 == S100_FDC_BASE;
    bool page = cyc->smemr && !cyc->sinta &&
                ((cfg->rom_on && (cyc->addr >> 8) == cfg->page) || cfg->poj_armed);
    out.decode = pipe || sio || fdc || page;
    out.blk = page ? S100_BLK_PAGE : fdc ? S100_BLK_FDC : pipe ? S100_BLK_PIPE : S100_BLK_SIO;
    out.phantom = page && cfg->ph_en;
    return out;
}

/* The ARM flip-flop across one bus cycle. */
typedef struct {
    bool arm;
} glue_ff_t;

static inline void glue_psync_rise(glue_ff_t *flop)
{
    flop->arm = true;
}

static inline void glue_wait_clr(glue_ff_t *flop)
{
    flop->arm = false;
}

static inline bool glue_prdy_low(const glue_ff_t *flop, const glue_out_t *out)
{
    return flop->arm && out->decode;
}

static inline bool glue_di_oe(const glue_out_t *out, const glue_cycle_t *cyc, bool pdbin)
{
    return out->decode && pdbin && (cyc->sinp || cyc->smemr);
}

#endif /* S100_GLUE_H */
