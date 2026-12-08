# Streak-Fit: Project Overview

<a href="https://youtu.be/FaJh6jkOYGQ?si=AOwge9kK5MBr4zb4"><img src="docs/images/demo-thumbnail.png" alt="Watch the Streak-Fit demo video on YouTube" width="346"></a>

▶ [Watch the demo on YouTube](https://youtu.be/FaJh6jkOYGQ?si=AOwge9kK5MBr4zb4)

## Motivation

Many people want to practise yoga exercises but don't have access to in-person classes. Online sessions help, but people don't get any feedback on whether they are doing the exercise correctly. Many people also end up practising alone, which makes it harder to stay motivated.

## Architecture: the three planes

<img src="docs/images/three-planes.png" alt="Browsers exchange video peer to peer, Node handles pages and events, and Django classifies poses" width="78%">

## Architecture, end to end

1. **Browser.** The webcam stream goes two ways: to other participants over **WebRTC (PeerJS)**, and into **MediaPipe Pose** running locally (WebAssembly/WebGL).
2. **Browser.** MediaPipe returns **33 landmarks** per frame. They are drawn on an **HTML5 canvas** as a skeleton overlay.
3. **Browser → server.** The landmarks are sent as JSON to `GET /landmarks?results=…` on the Django backend.
4. **Server: embed.** Centre on the hips, divide by body size, and build 23 joint-to-joint vectors (69 numbers).
5. **Server: classify.** A two-stage k-NN search against the CSV pose database gives votes such as `{tree: 8, mountain: 2}`.
6. **Server: smooth.** An exponential moving average (EMA) over the last 10 frames.
7. **Server: score.** Joint angles are compared with target angles, giving an accuracy score and the top two joints to fix.
8. **Server → browser.** The response is `{pose, accuracy, feedback}`.

> **Why send keypoints instead of video?** The server receives about 1 KB of keypoints per frame instead of a video frame.

## The scale/translation-invariant embedder

Person B is Person A scaled 3× (standing closer) and standing in a different spot.

<img src="docs/images/t-pose-normalisation.png" alt="Two T-poses of different sizes land on the same coordinates after normalisation" width="60%">

**Raw landmarks** (pixels, y points down)

| Landmark | Person A (far) | Person B (near) |
|---|---|---|
| Left hip | (190, 300) | (570, 350) |
| Right hip | (210, 300) | (630, 350) |
| Left shoulder | (185, 260) | (555, 230) |
| Left wrist | (145, 260) | (435, 230) |
| Left ankle | (190, 380) | (570, 590) |

### Step A: subtract the hip centre (fixes position)

The hip centre is `(left_hip + right_hip) / 2`: (200, 300) for A and (600, 350) for B.

| Landmark | A − centre | B − centre |
|---|---|---|
| Left shoulder | (−15, −40) | (−45, −120) |
| Left wrist | (−55, −40) | (−165, −120) |
| Left ankle | (−10, 80) | (−30, 240) |

Both now stand at the origin, but B is still exactly 3× bigger.

### Step B: divide by body size (fixes scale)

```
torso = distance(shoulder midpoint, hip midpoint)      → A: 40 px,  B: 120 px
size  = max(2.5 × torso, farthest landmark from centre)

A: max(2.5 × 40  = 100, ankle at 80.6)  = 100
B: max(2.5 × 120 = 300, ankle at 241.9) = 300

every point ← 100 × point / size
```

| Landmark | A ÷ 100 × 100 | B ÷ 300 × 100 |
|---|---|---|
| Left shoulder | (−15, −40) | (−15, −40) |
| Left wrist | (−55, −40) | (−55, −40) |
| Left ankle | (−10, 80) | (−10, 80) |

### Design choices

- **Hips as the origin:** the most stable point on the body, near the centre of mass and present in nearly every pose.
- **Torso for scale:** it barely changes length between poses, unlike arms and legs. 2.5 torso lengths is roughly full body height.

## The two-stage k-NN classifier

**k-NN in one sentence:** find the k most similar examples you have already seen, and go with the majority.

- **k = 10:** the 10 most similar examples vote.

### Worked example (shrunk to 4 numbers)

```
User = [50, 50, 20, 0]     (arms up, left knee out)
```

For each database sample, take the difference feature by feature, ignoring the sign:

| Sample | Label | Numbers | Differences | Worst | Average |
|---|---|---|---|---|---|
| S1 | tree | [48, 52, 18, 2] | 2, 2, 2, 2 | 2 | 2.0 |
| S2 | tree | [45, 55, 25, 0] | 5, 5, 5, 0 | 5 | 3.75 |
| **S3** | **mountain** | **[50, 50, 0, 0]** | **0, 0, 20, 0** | **20** | **5.0** |
| S4 | tree | [42, 58, 26, 6] | 8, 8, 6, 6 | 8 | 7.0 |
| S5 | warrior | [0, 0, 20, 10] | 50, 50, 0, 10 | 50 | 27.5 |
| S6 | tree | [53, 47, 32, 6] | 3, 3, 12, 6 | 12 | 6.0 |

| | Good at | Bad at |
|---|---|---|
| **Stage 1:** worst difference (Chebyshev / L∞) | Catching deal-breakers | Ranking; over-punishes single glitches |
| **Stage 2:** average difference (Manhattan / L1) | Overall similarity | Hides deal-breakers in the average |

## EMA smoothing

**Prediction jitter:** because each frame is classified independently and keypoints shift slightly, the predicted pose can flicker between frames even while the user holds still. A held tree pose can produce:

```
Frame:   1     2     3     4         5     6
Result:  tree  tree  tree  MOUNTAIN  tree  tree
```

### The weights (α = 0.2, window = 10 frames)

| Frame | now | 1 ago | 2 ago | 3 ago | 4 ago | … | 9 ago |
|---|---|---|---|---|---|---|---|
| Weight | 1.0 | 0.8 | 0.64 | 0.51 | 0.41 | … | 0.13 |

Each step back is worth 80% of the frame after it (1 − α = 0.8). The current frame contributes about 22%, and the last 3 frames about 55%.

### Example 1: a glitch is absorbed

| Frame | Votes |
|---|---|
| 1 | tree 10 |
| 2 | tree 10 |
| 3 | tree 10 |
| **4 (glitch)** | **tree 4, mountain 6** |

```
weights (newest first): 1.0, 0.8, 0.64, 0.51     total = 2.95
tree     = (4×1.0 + 10×0.8 + 10×0.64 + 10×0.51) / 2.95 ≈ 7.97
mountain = (6×1.0) / 2.95                              ≈ 2.03
```

Without smoothing, frame 4 says mountain. With EMA it stays **tree, about 80% confident**.

### The trade-off: choosing α

| | Small α (e.g. 0.1) | Large α (e.g. 0.5) |
|---|---|---|
| Old frames fade | slowly | quickly |
| Glitch resistance | very smooth | more flicker |
| Reaction to real changes | more lag | faster |

## Pose accuracy, angle by angle

The classifier answers **which** pose this is. The angle layer answers **how well** you are doing it: it measures joint angles.

```
angle at B = arccos( (A−B)·(C−B) / (|A−B| × |C−B|) ),  always between 0° and 180°
```

| Angle | Body parts (**bold** = where measured) |
|---|---|
| ARM | Shoulder, **elbow**, wrist |
| HAND_HIP | Elbow, **shoulder**, hip |
| LEG | Hip, **knee**, ankle |
| HIP_KNEE | Shoulder, **hip**, knee |

### 1. ARM: is the elbow straight?

<img src="docs/images/angle-arm.png" alt="Elbow angles on the sample pose" width="447">

| Name in code | Side | Target | In photo | Target − actual |
|---|---|---|---|---|
| `LEFT_ARM_ANGLE` | person's right | 180° | 167° | +13° |
| `RIGHT_ARM_ANGLE` | person's left | 180° | 165° | +15° |

### 2. HAND_HIP: where is the arm, relative to the torso?

<img src="docs/images/angle-hand-hip.png" alt="Shoulder angles on the sample pose" width="447">

| Name in code | Side | Target | In photo | Target − actual |
|---|---|---|---|---|
| `LEFT_HAND_HIP_ANGLE` | person's right | 90° | 107° | −17° |
| `RIGHT_HAND_HIP_ANGLE` | person's left | 90° | 107° | −17° |

### 3. LEG: is the knee straight?

<img src="docs/images/angle-leg.png" alt="Knee angles on the sample pose" width="447">

| Name in code | Side | Target | In photo | Target − actual |
|---|---|---|---|---|
| `LEFT_LEG_ANGLE` | person's right | 180° | 179° | +1° |
| `RIGHT_LEG_ANGLE` | person's left | 180° | 178° | +2° |

### 4. HIP_KNEE: how far is the torso folded at the hip?

<img src="docs/images/angle-hip-knee.png" alt="Hip angles on the sample pose" width="447">

| Name in code | Side | Target | In photo | Target − actual |
|---|---|---|---|---|
| `LEFT_HIP_KNEE_ANGLE` | person's right | 120° | 138° | −18° |
| `RIGHT_HIP_KNEE_ANGLE` | person's left | 45° | 49° | −4° |

## How the score is computed

```
closeness of one angle = 1 − |target − actual| / 180
angleScore             = average closeness
classScore             = smoothed votes / 10
accuracy               = 100 × (0.6 × classScore + 0.4 × angleScore)
```

The accuracy is **0** if the predicted pose is not the expected one.

### Worked example

8 of 10 neighbours say tree, so `classScore` = 0.8. Joints are off by 20° on average, so `angleScore` = 1 − 20/180 ≈ 0.889.

```
accuracy = 100 × (0.6 × 0.8 + 0.4 × 0.889) = 100 × 0.836 ≈ 84
```

The class confidence gets more weight (60%) because it comes from labelled data; the target angles are hand-set approximations.

## Target architecture for production

This is the proposed design, not what is built today.

<img src="docs/images/target-architecture.png" alt="Target production design: peers score their own poses and send video through SFU servers, with a TURN relay, while requests and events go through a load balancer to an API server backed by Postgres and Redis" width="78%">

### Solving the leaderboard update bottleneck

**Bottleneck today:** each score change is saved to MongoDB, then a signal is broadcast to every connected browser, in all rooms, and each one fetches its leaderboard again. One update costs one database read per browser.

**Proposed solution:** keep live scores in Redis and use publish/subscribe, so the new scores are pushed only to the room they belong to.

<img src="docs/images/leaderboard-pubsub.png" alt="A rep from Browser A reaches API server 1, which updates leaderboard:42 in Redis and publishes to channel room:42; both subscribed API servers receive it and send the scores to their browsers" width="78%">

1. Browser A reports a rep to its API server.
2. The server updates `leaderboard:42` (a Redis sorted set, so it stays ranked).
3. The server publishes the scores to the `room:42` channel.
4. Redis delivers them to every server subscribed to that room, and each server sends them to its own browsers.
