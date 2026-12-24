// Run only after an explicit request for on-device transcription.
let transcriber
self.onmessage=async ({data})=>{
  try{
    if(data.load){
      const {pipeline,env}=await import('https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.7.2/dist/transformers.min.js')
      env.allowLocalModels=false
      env.backends.onnx.wasm.numThreads=1
      transcriber=await pipeline('automatic-speech-recognition','Xenova/whisper-tiny',{
        revision:'5332fcc35e32a33b86612b9a57a89be7906102b1',device:'wasm',dtype:'q8'
      })
      self.postMessage({ready:true})
    }else{
      const result=await transcriber(data.samples,{language:data.language,task:'transcribe',max_new_tokens:72})
      self.postMessage({text:result.text})
    }
  }catch(err){
    self.postMessage({error:true})
  }
}
