/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Actual service policy and Z80 C worker behind a mocked copied IPC link. */
#include <string.h>
#include <setjmp.h>
#define ENGINE_SURFACE
#define ENGINE_SERVER_HOST_TEST
#define udeks_program_main surface_server_main
#include "../../user/services/engine/server.c"
#undef udeks_program_main
#include "udeks/native_surface.h"
volatile unsigned char udeks_native_console_record[38],udeks_worker_output[64],udeks_worker_mailbox[64];
unsigned char udeks_errno,test_mode,test_bad_at,test_bad_value,test_fail_chunk;
unsigned char test_request[8],test_wire[16],test_len,test_live,test_pending;
unsigned int test_sends,test_receives,test_closes,test_lookups,test_worker_calls;
static jmp_buf worker_return;
static udeks_ipc_handle test_handle=456;
extern void z80_main(void);
void udeks_z80_yield(void) { longjmp(worker_return,1); }
unsigned char udeks_native_request_version(unsigned char op,unsigned char fd,unsigned char count,unsigned char minor)
{
    (void)op;(void)fd;(void)count;(void)minor;++test_worker_calls;
    memset((void *)udeks_worker_mailbox,0,64);memcpy((void *)udeks_worker_mailbox,"UDEK",4);
    udeks_worker_mailbox[5]=3;udeks_worker_mailbox[6]=1;udeks_worker_mailbox[7]=P[0];
    udeks_worker_mailbox[12]=P[1];udeks_worker_mailbox[14]=P[2];udeks_worker_mailbox[16]=P[3];
    if(!setjmp(worker_return))z80_main();
    P[0]=udeks_worker_mailbox[18];P[1]=udeks_worker_mailbox[19];P[2]=25;
    if(test_mode==12) { udeks_errno=5;return 255; }
    if(test_mode==13)P[2]=24;
    return 3;
}
unsigned char surface_test_request(unsigned int sender,const unsigned char *p,unsigned char n)
{
    unsigned char error;
    memcpy(packet,p,n>16?16:n);
    error=ENGINE_SURFACE_VALIDATE(packet,n);
    if(!error)error=surface_work(sender);
    packet[1]=2;packet[4]=error;
    if(error)packet[5]=packet[6]=packet[7]=0;
    test_len=8+packet[7];memcpy(test_wire,packet,test_len);
    /* Borrowed output is lost as soon as this service issues IPC. */
    memset((void *)udeks_worker_output,0xcc,64);
    return error;
}
void surface_test_reset(void)
{
    test_mode=0;test_live=0;udeks_surface_abort();
    test_mode=0;test_bad_at=255;test_bad_value=0;test_fail_chunk=0;
    test_sends=test_receives=test_closes=test_lookups=test_worker_calls=0;
    test_pending=0;test_live=0;surface_peer=0;engine_server_jobs=0;
    memset(test_wire,0,16);memset(test_request,0,8);udeks_errno=0;
}
udeks_ipc_handle udeks_ipc_lookup(const unsigned char *name)
{ (void)name;++test_lookups;if(test_mode==1) { udeks_errno=2;return 0; }return 123; }
udeks_ipc_handle udeks_ipc_create(const unsigned char *name)
{
    (void)name;
    if(test_mode==2 || test_live) { udeks_errno=28;return 0; }
    test_live=1;return ++test_handle;
}
unsigned char udeks_ipc_close(udeks_ipc_handle h)
{
    (void)h;++test_closes;
    if(test_mode==9) { udeks_errno=5;return 255; }
    test_live=0;test_pending=0;udeks_errno=0;return 0;
}
unsigned char udeks_sleep(unsigned int ticks) { (void)ticks;return 0; }
unsigned char udeks_ipc_send(udeks_ipc_handle dest,udeks_ipc_handle src,const unsigned char *p,unsigned char n)
{
    (void)dest;++test_sends;
    if(test_mode==3 || (test_mode==4 && test_sends<3)) { udeks_errno=11;return 255; }
    if(test_mode==5) { udeks_errno=9;return 255; }
    memcpy(test_request,p,8);surface_test_request(src,p,n);test_pending=1;udeks_errno=0;return 0;
}
unsigned char udeks_ipc_receive(udeks_ipc_handle h,udeks_ipc_handle *sender,unsigned char *p,unsigned char capacity)
{
    (void)h;(void)capacity;++test_receives;
    if(!test_pending || test_mode==6) { udeks_errno=11;return 255; }
    *sender=test_mode==7?124:123;memcpy(p,test_wire,test_len);test_pending=0;
    if(test_request[6]==test_fail_chunk && test_bad_at<16)p[test_bad_at]=test_bad_value;
    if(test_mode==8) { p[4]=38;p[5]=p[6]=p[7]=0;return 8; }
    if(test_mode==10)return 7;
    if(test_mode==11) { p[4]=5;p[5]=1;p[6]=p[7]=0;return 8; }
    return test_len;
}
