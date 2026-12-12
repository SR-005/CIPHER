import cv2
import asyncio
import threading
import time
import queue
import os
import gc
from fastapi.responses import FileResponse
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from ultralytics import YOLO
from huggingface_hub import hf_hub_download

from auth.authroute import router as authrouter 
from routes.clientroute import router as clientrouter
from routes.adminroute import router as adminrouter
from vision.occlusion import AdaptiveOcclusionDetector
from vision.recorder import ContinuousRecorder, IncidentRecorder

import config

app=FastAPI(title="CIPHER")

#other routes
app.include_router(authrouter)
app.include_router(clientrouter)
app.include_router(adminrouter)

orgins=["http://localhost:5173", "http://localhost:5174"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

currentframebytes=None
maineventloop=None
rawframequeue=queue.Queue(maxsize=1)

'''modelpath=hf_hub_download(repo_id="Subh775/Threat-Detection-YOLOv8n", filename="weights/best.pt")
model=YOLO(modelpath)    #initializing model'''

model=YOLO("yolov8s.pt")

class ConnectionManager:
    def __init__(self):
        self.activeconnections: list[WebSocket]=[]

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.activeconnections.append(websocket)
        print(f"New Client Connected. ({len(self.activeconnections)}) ")

    def disconnect(self, websocket: WebSocket):
        if websocket in self.activeconnections:
            self.activeconnections.remove(websocket)
            print(f"Client Disconnected. ({len(self.activeconnections)}) ")

    async def broadcast(self,data: dict):
        for connection in list(self.activeconnections):
            try:
                await connection.send_json(data)
            except:
                self.disconnect(connection)

alertmanager=ConnectionManager()

def dispatchalert(payload: dict):
    global maineventloop
    if maineventloop is not None and maineventloop.is_running():
        asyncio.run_coroutine_threadsafe(alertmanager.broadcast(payload), maineventloop)


#Producer Thread: Pulls frames from the camera and places them onto the queue
def streamreaderthread():
    global rawframequeue
    recorder=ContinuousRecorder()
    capture=cv2.VideoCapture(config.cameraurl) 
    
    while True:
        if not capture.isOpened():                      #if no video feed is available
            print("The Camera is not Connected. Retrying in 1s")
            time.sleep(1)    
            capture=cv2.VideoCapture(config.cameraurl)  
            continue

        #try and check if read is success, else print message
        try:
            success,frame=capture.read()            #if camera feed is available: read the frame
        except cv2.error as e:
            print(f"OpenCV read error: {e}. Re-establishing stream...")
            capture.release()
            gc.collect()
            time.sleep(1)
            capture=cv2.VideoCapture(config.cameraurl)
            continue

        if not success:
            print("Dropped Frame. Re-establishing the stream")
            capture.release()
            time.sleep(1)
            capture=cv2.VideoCapture(config.cameraurl)
            continue

        recorder.writeframes(frame)   #calling the recording class for recording raw footage to NVR
        
        if rawframequeue.full():        #when the new frame is grabbed, but the queue is full
            try:
                rawframequeue.get_nowait()  #delete the current frame
            except queue.Empty:
                pass

        try:
            rawframequeue.put_nowait(frame) #insert the new frame into the queue.
        except queue.Full:
            pass


#Consumer Thread: Pulls the latest frames from the Queue and runs Yolo Inference
def inferenceworkerthread():
    global currentframebytes
    requiredhits=2

    occlusiondetector=AdaptiveOcclusionDetector()
    incidentrecorder=IncidentRecorder(dispatchalert)
    occlusioncounter=0
    
    while True:
        try:
            frame=rawframequeue.get(timeout=1.0)    #get the frame from the queue
        except queue.Empty:
            continue

        isoccluded,contrastratio,sharpnessratio=occlusiondetector.update(frame)

        if occlusiondetector.iscalibrated:
            if isoccluded:
                occlusioncounter=occlusioncounter+1
                print("The CAMERA IS OBSTRUCTED!!!!")
            else:
                occlusioncounter=0

        #YOLO Proccessing here
        result=model(frame, classes=config.targetclass, conf=config.confidence, imgsz=640, verbose=False)      #classes=[0] targets persons only, verbose=False suppresses thinking logs
        labelledframe=result[0].plot()

        boxes=result[0].boxes                   #check if there is any event happening
        for box in result[0].boxes:
            classid=int(box.cls[0])
            confidence=float(box.conf[0])
            classname=model.names[classid]
            print(f"Detected: {classname} ({classid}) with {confidence:.2f} confidence")

        hasthreat=len(boxes)>0
        incidentrecorder.update(labelledframe, hasthreat)

        #compressing video frames to JPEG Images
        _,buffer=cv2.imencode('.jpg',labelledframe)
        currentframebytes=buffer.tobytes()


@app.on_event("startup")
async def startupevent():
    global maineventloop
    maineventloop=asyncio.get_running_loop()

    #Start the camera recorder loop
    readerthread=threading.Thread(target=streamreaderthread, daemon=True)
    readerthread.start()

    #Start the processing thread 
    workerthread=threading.Thread(target=inferenceworkerthread, daemon=True)
    workerthread.start()
    print("Both Reader and Inference worker Thread has started!")


#this endpoint will be used by frontend to stream video
@app.websocket("/ws/video")
async def videowebsocket(websocket: WebSocket):         
    await websocket.accept()
    print("Client connected to WebSocket")

    try:
        while True:
            if currentframebytes:
                await websocket.send_bytes(currentframebytes)   #send bytes to software
                await asyncio.sleep(0.033)          #30FPS
            else:
                await asyncio.sleep(0.05)
    except WebSocketDisconnect:
        print("Client disconnected")
    except Exception as e:
        print(f"WebSocket error: {e}")

@app.websocket("/ws/alerts")
async def alertswebsocket(websocket: WebSocket):
    await alertmanager.connect(websocket)
    try:
        while True:
            # Keeps connection open and receives client heartbeat/pings
            await websocket.receive_text()
    except WebSocketDisconnect:
        alertmanager.disconnect(websocket)
    except Exception:
        alertmanager.disconnect(websocket)

@app.get("/")
async def get_test_page():
    """Serves a basic HTML page to test the WebSocket stream."""
    return FileResponse("stream.html")

#for laptop only
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app,port=8000)

#cross platform- use ipcongif IPv4 Addess as host
'''if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app,host="0.0.0.0" ,port=8000)'''

