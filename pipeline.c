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
 if(argc!=7)return 1;
 int src_hz=atoi(argv[4]), input_ch=atoi(argv[5]), out_hz=atoi(argv[6]);
 if((src_hz!=48000 && src_hz!=44100) || (input_ch!=1 && input_ch!=2) ||
    (out_hz!=48000 && out_hz!=44100))return 1;
 void *loader=dlopen("libfiio_decoder.so",RTLD_NOW|RTLD_LOCAL);
 if (!loader){fprintf(stderr,"%s\n",dlerror());return 2;}
 BIND(wzInitAllFileHandle);BIND(WzCloseAllFileHandle);BIND(AudioCodecOpen);BIND(AudioCodecClose);BIND(AudioCodecRead);BIND(GetAudioMediaInfo);
 BIND(AudioCodecResampleInit);BIND(AudioCodecResampleUninit);BIND(AudioCodecResample);
 wzInitAllFileHandle();
 struct MediaInfo *m=NULL;
 int r=GetAudioMediaInfo(argv[1], &m);
 if(r<=0 || !m){fprintf(stderr,"info=%d\n",r);return 4;}
 int rate=m->sampleRate;
 fprintf(stderr,"reported rate=%d channels=%d bits=%d duration=%d cover=%ld\n",rate,m->channels,m->bit_per_sample,m->duration,m->picSize);
 int h=AudioCodecOpen(argv[1], argc>3?argv[3]:NULL, NULL,argc>4?atoi(argv[4]):0);
 if(h<0) return 5;
 FILE* f=fopen(argv[2],"wbx");
 if(!f)return 6;
 int bytes,total=0,empty=0,decoded=0;
 int target=src_hz, channels=input_ch, output=out_hz;
 resample_t in={target,32,channels,0},out={output,32,2,0};
 int use=channels==1||target!=output;
 if(use && AudioCodecResampleInit(&in,&out)<0)return 9;
 static unsigned char expanded[1048576];
 fprintf(stderr,"input/output frame bytes %d / %d\n",in.frame_size,out.frame_size);

 int32_t buf[16384];
 while(total<250000000){
    bytes=AudioCodecRead(h,(char*)buf,sizeof buf);
    if(!bytes && ++empty<20){usleep(5000);continue;}
    if(bytes<=0||bytes>sizeof buf)break;
    empty=0; decoded+=bytes;
    unsigned char *data=(unsigned char *)buf;
    if(use){
      bytes=AudioCodecResample(&in,&out,data,bytes,expanded);
      if(bytes<0 || bytes>sizeof expanded)return 10;
      data=expanded;
    }
    total+=bytes;
    if (fwrite(data,1,bytes,f)!=bytes)return 7;
 }
 if(use)AudioCodecResampleUninit();
 fclose(f);
 fprintf(stderr,"end=%d bytes=%d S32 stereo frames=%d decoded=%d audio_seconds=%.6f\n",bytes,total,total/8,decoded,total/(8.0*output));
 AudioCodecClose(h);WzCloseAllFileHandle();dlclose(loader);
 return bytes==-1 && total>0?0:8;
}
