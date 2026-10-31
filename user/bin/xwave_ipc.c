/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Opt-in disk app. The direct XWAVE.BIN is deliberately unchanged. */
#include "udeks/banked_graphics.h"
#include "udeks/wave_paths.h"
#include "udeks/native_surface.h"
extern volatile unsigned char udeks_graphics_record[38];
extern unsigned char __fastcall__ gfx_request(unsigned char operation);
extern void gfx_sleep(void);
extern void gfx_yield(void);
#define R udeks_graphics_record
#define P (udeks_graphics_record+14)
#define projection udeks_wave_projection_state
signed char native_wave_samples[UDEKS_WAVE_SAMPLES];
unsigned char native_wave_paths[UDEKS_WAVE_PATH_BYTES];
unsigned char native_wave_rows,native_wave_presents,native_wave_failure;
unsigned int native_wave_width;
unsigned char native_wave_height;
static unsigned char handle,active;
static unsigned char fail(unsigned char error)
{
    native_wave_failure=error;
    udeks_surface_abort();
    return error;
}
unsigned char udeks_graphical_main(void)
{
    unsigned char i,event,status;
    unsigned int width;
    unsigned char height;
    /* Report absent/incompatible services instead of replaying via worker. */
    if(udeks_surface_begin(0))return fail(udeks_errno);
    active=1;
    for(i=0;i<24;++i)P[i]=0;
    P[1]=28;P[3]=28;P[4]=176;P[5]=112;P[6]=0x0e;
    for(i=0;i<8;++i)P[7+i]="XWAVEIPC"[i];
    if(gfx_request(UDEKS_GFX_CREATE))return fail(1);
    handle=R[11];
    for(;;) {
        P[1]=handle;P[2]=native_wave_width;P[3]=native_wave_width>>8;P[4]=native_wave_height;
        if(gfx_request(UDEKS_GFX_EVENT))return fail(2);
        event=P[0];if(!event) { udeks_surface_abort();return 0; }
        width=P[4]|((unsigned int)P[5]<<8);height=P[6];
        if(native_wave_rows<21) {
            if(!active) {
                if(udeks_surface_begin(native_wave_rows))return fail(udeks_errno);
                active=1;
            }
            status=udeks_surface_poll(native_wave_samples+(unsigned int)native_wave_rows*25u);
            if(status==UDEKS_IO_ERROR)return fail(udeks_errno);
            if(status) { ++native_wave_rows;active=0; }
        } else if(event==UDEKS_GFX_RESIZED) {
            if(width!=projection.width || height!=projection.height)
                if(!udeks_wave_paths_begin(width,height))return fail(4);
            if(projection.done) {
                P[1]=handle;
                P[2]=(unsigned int)native_wave_paths;P[3]=(unsigned int)native_wave_paths>>8;
                P[4]=UDEKS_WAVE_PATH_BYTES&255u;P[5]=UDEKS_WAVE_PATH_BYTES>>8;
                if(gfx_request(UDEKS_GFX_PATHS))return fail(5);
                native_wave_width=width;native_wave_height=height;++native_wave_presents;
            } else {
                udeks_wave_paths_step(native_wave_samples,native_wave_paths);
                gfx_yield();continue;
            }
        }
        gfx_sleep();
    }
}
