#define MAKE_NEW_FIIO_DECODER
#include "fiio_decoder.h"
#include <stdio.h>
#include <dlfcn.h>
#include <stdint.h>
#include <string.h>
#include <unistd.h>
#include <stdlib.h>
#define BIND(f) __typeof__(f) * f = dlsym(loader, #f);if(!f){fprintf(stderr,"%s\n",dlerror());return 3;}
int main(int argc, char **argv) {
 if(argc<3)return 1;
 void *loader=dlopen("libfiio_decoder.so",RTLD_NOW|RTLD_LOCAL);
 if (!loader){fprintf(stderr,"%s\n",dlerror());return 2;}
 BIND(wzInitAllFileHandle);BIND(WzCloseAllFileHandle);BIND(AudioCodecOpen);BIND(AudioCodecClose);BIND(AudioCodecRead);BIND(GetAudioMediaInfo);
 wzInitAllFileHandle();
 struct MediaInfo *m=NULL;
 int r=GetAudioMediaInfo(argv[1], &m);
 if(r<=0 || !m){fprintf(stderr,"info=%d\n",r);return 4;}
 int rate=m->sampleRate;
 fprintf(stderr,"reported rate=%d channels=%d bits=%d duration=%d cover=%ld\n",rate,m->channels,m->bit_per_sample,m->duration,m->picSize);
 int h=AudioCodecOpen(argv[1], argc>3?argv[3]:NULL, argc>5?argv[5]:NULL,argc>4?atoi(argv[4]):0);
 if(h<0) return 5;
 FILE* f=fopen(argv[2],"wb");
 if(!f)return 6;
 int bytes,total=0,empty=0;
 int32_t buf[16384];
 while(total<250000000){
    bytes=AudioCodecRead(h,(char*)buf,sizeof buf);
    if(!bytes && ++empty<20){usleep(5000);continue;}
    if(bytes<=0||bytes>sizeof buf)break;
    empty=0;total+=bytes;
    if (fwrite(buf,1,bytes,f)!=bytes)return 7;
 }
 fclose(f);
 fprintf(stderr,"end=%d bytes=%d S32 stereo frames=%d seconds_at_output=%.6f\n",bytes,total,total/8,total/(8.0*(argc>4?atoi(argv[4]):rate)));
 AudioCodecClose(h);WzCloseAllFileHandle();dlclose(loader);
 return bytes==-1 && total>0?0:8;
}
