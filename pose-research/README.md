# pose-research

How the pose reference database used by `pose-api` was built.

| File | What it is |
|---|---|
| `Pose_classification_(extended).ipynb` | Colab notebook. It runs labelled images through MediaPipe Pose, writes one CSV of landmarks per pose, and filters out wrong detections and outliers with the same classifier used in the API. It is adapted from MediaPipe's pose classification notebook. |
| `yoga_pose_recognizer.py` | Desktop prototype of the whole pipeline (webcam, OpenCV window, embedder, two-stage k-NN, EMA, angle feedback). |
| `mediapipe_utils.py` | Helper module the prototype imports (landmark index map). |

The images come from the [Yoga-82](https://sites.google.com/view/yoga-82/home) dataset (Verma et al., 2020, arXiv:2004.10362). Download them from the dataset's own links, because they are not stored in this repository.

The resulting CSVs are in `pose-api/pose_csvs/`, grouped by wellness track.

To run the prototype, install `mediapipe`, `opencv-python` and `numpy`, copy or link a `pose_csvs` folder next to the script, and run:

```bash
python yoga_pose_recognizer.py --expected_pose tree --track beginners
```
