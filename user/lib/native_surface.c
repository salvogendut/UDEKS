/* SPDX-License-Identifier: GPL-3.0-or-later */
#include "udeks/native_surface.h"
#include "udeks/task_request.h"
static unsigned char packet[16],row_bytes[25],row,offset,waiting;
static unsigned int job,budget;
static udeks_ipc_handle endpoint,peer;
static unsigned char finish(unsigned char error)
{
    if(endpoint && udeks_ipc_close(endpoint) && !error)error=udeks_errno;
    endpoint=0;
    udeks_errno=error;
    return error?UDEKS_IO_ERROR:0;
}
unsigned char udeks_surface_abort(void) { return finish(0); }
unsigned char udeks_surface_begin(unsigned char next_row)
{
    if(endpoint) { udeks_errno=UDEKS_TREQ_EBUSY;return UDEKS_IO_ERROR; }
    if(next_row>=21) { udeks_errno=UDEKS_TREQ_EINVAL;return UDEKS_IO_ERROR; }
    peer=udeks_ipc_lookup((const unsigned char *)"engine");
    if(!peer)return UDEKS_IO_ERROR;
    endpoint=udeks_ipc_create((const unsigned char *)"engreply");
    if(!endpoint)return UDEKS_IO_ERROR;
    if(!++job)++job;
    row=next_row;offset=0;waiting=0;budget=600;
    return 0;
}
unsigned char udeks_surface_poll(signed char *output)
{
    udeks_ipc_handle sender;
    unsigned char n,i,count;
    if(!endpoint) { udeks_errno=UDEKS_TREQ_EBADF;return UDEKS_IO_ERROR; }
    if(!output)return finish(UDEKS_TREQ_EINVAL);
    if(!budget--)return finish(UDEKS_TREQ_EAGAIN);
    count=offset==24?1:8;
    if(!waiting) {
        packet[0]=2;packet[1]=1;packet[2]=(unsigned char)job;packet[3]=(unsigned char)(job>>8);
        packet[4]=5;packet[5]=row;packet[6]=offset;packet[7]=count;
        if(udeks_ipc_send(peer,endpoint,packet,8)) {
            if(udeks_errno!=UDEKS_TREQ_EAGAIN)return finish(udeks_errno);
        } else waiting=1;
        return 0;
    }
    n=udeks_ipc_receive(endpoint,&sender,packet,16);
    if(n==UDEKS_IO_ERROR) {
        if(udeks_errno!=UDEKS_TREQ_EAGAIN)return finish(udeks_errno);
        return 0;
    }
    if(sender!=peer || n<8 || packet[0]!=2 || packet[1]!=2 ||
       packet[2]!=(unsigned char)job || packet[3]!=(unsigned char)(job>>8))
        return finish(UDEKS_TREQ_EPROTO);
    if(packet[4]) {
        if(packet[4]==255 || n!=8 || packet[5] || packet[6] || packet[7])
            return finish(UDEKS_TREQ_EPROTO);
        return finish(packet[4]);
    }
    if(n!=8+count || packet[5]!=row || packet[6]!=offset || packet[7]!=count)
        return finish(UDEKS_TREQ_EPROTO);
    for(i=0;i<count;++i)row_bytes[offset+i]=packet[8+i];
    offset+=count;waiting=0;
    if(offset<25)return 0;
    if(finish(0))return UDEKS_IO_ERROR;
    for(i=0;i<25;++i)output[i]=(signed char)row_bytes[i];
    return 1;
}
