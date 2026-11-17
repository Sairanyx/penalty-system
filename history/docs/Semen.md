Week 4  


Install Reolink Client (macOS). Come to the lab on Thursday or Friday (D-Link power cable expected to arrive cause now we only connect to 1 cam at a time) to see all 4 cameras running. Get familiar with that. 

Write a script that starts recording all 4 cameras at the same time (RTSP + FFmpeg, no re-encoding). I think that guy Uras (the engineer) has configured the IP addresses of cameras. One IP is on the board in the room. The rest I think you can find from the router and when you connect it I guess. I have a usbc-ethernet adapter if you need. I’ll show you on Thursday or Friday. Write down which IP is which camera, for cameras.yaml. Password for the cameras and router: ask Eduard, put it in .env (CAMERA_PASSWORD).   

Save videos with our folder and naming convention: data/raw/<date>_s<NN>/cam1...4.mp4 + session.yaml (see docs/complicated_team_plan/Part1_Capture.md). I think cams now have a different name like rgb_cam1 or something.  

Adapt vid_to_photos.py: raw videos → frames in data/processed/, in a good-quality format ready for Claudia's annotation. 

Optional: an upload script to OneDrive (rclone). 

Code: runnable scripts in scripts/capture/, functions in src/penalty_system/capture/. Or name capture how you like of course. Settings in YAML configs. Document it. 

Deadline: ready for data collection Tuesday morning cause Claudia needs data to start soon. 

 