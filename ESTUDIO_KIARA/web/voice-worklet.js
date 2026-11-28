class KiaraVoiceChunks extends AudioWorkletProcessor{
 constructor(){super();this.buf=new Float32Array(Math.round(sampleRate*8));this.overlap=Math.round(sampleRate*2);this.n=0;}
 process(inputs){const channels=inputs[0];if(!channels?.length)return true;for(let i=0;i<channels[0].length;i++){let x=0;for(const channel of channels)x+=channel[i]||0;this.buf[this.n++]=x/channels.length;if(this.n===this.buf.length){const out=this.buf.slice();this.port.postMessage(out,[out.buffer]);this.buf.copyWithin(0,this.buf.length-this.overlap);this.n=this.overlap;}}return true;}
}
registerProcessor('kiara-voice-chunks',KiaraVoiceChunks);
