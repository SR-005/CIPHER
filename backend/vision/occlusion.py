import cv2
import numpy as np
import config

class AdaptiveOcclusionDetector:
    def __init__(self, calibrationframes: int=config.caliberationframes):
        self.calibrationframes=calibrationframes
        self.iscalibrated=False

        #Baseline Data Accumulaters(During Warmup)
        self._collectedstddevs=[]
        self._collectedlaplacians=[]

        self.baselinestddevs=1.0
        self.baselinelaplacians=1.0

    def update(self, frame) -> tuple[bool, float, float]:
        resized=cv2.resize(frame, (320,180))                    #reducing the size of each frames
        gray=cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)          #converting frames to grayscale

        _, stddev=cv2.meanStdDev(gray)
        currentstd=float(stddev[0][0])

        laplacianmatrix=cv2.Laplacian(gray, cv2.CV_64F)
        currentlap=float(laplacianmatrix.var())

        if not self.iscalibrated:
            self._collectedstddevs.append(currentstd)
            self._collectedlaplacians.append(currentlap)

            if len(self._collectedstddevs)>=self.calibrationframes:
                self.baselinestddevs=max(float(np.mean(self._collectedstddevs)), 1.0)
                self.baselinelaplacians=max(float(np.mean(self._collectedlaplacians)), 1.0)
                self.iscalibrated=True
            return False, 1.0, 1.0

        #calculate the relative difference of current and baseline values
        contrastratio=currentstd/self.baselinestddevs
        sharpnessratio=currentlap/self.baselinelaplacians

        isoccluded=(contrastratio<0.25) and (sharpnessratio<0.25)

        if not isoccluded:
            alpha=0.005
            self.baselinestddevs=(alpha*currentstd)+((1.0-alpha)*self.baselinestddevs)
            self.baselinelaplacians=(alpha*currentlap)+((1.0-alpha)*self.baselinelaplacians)
        return isoccluded,contrastratio,sharpnessratio