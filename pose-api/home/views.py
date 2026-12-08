from django.shortcuts import render, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from django.core.files import File
import json
import collections

from .script import recognize_pose


@csrf_exempt
def home(request): 
    return render(request, "index.html")

@csrf_exempt
def landmarks(request): 
    if request.method == 'GET':
        results = json.loads(request.GET['results'])
        expected_pose = request.GET['expected_pose']
        # # print(results)
        frame_height, frame_width = 1280, 720     

        # print(results)       
        
        pose_landmarks = results

        if pose_landmarks is not None:
            predicted_pose = recognize_pose(results,frame_height, frame_width, expected_pose)
            predicted_pose = json.dumps(predicted_pose)
            return JsonResponse(predicted_pose, safe=False) # Sending an success response
        return HttpResponse("Pose not detected")
    else:
        return HttpResponse("Request method is not a GET")
    




    

