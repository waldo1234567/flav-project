import json
import os
import boto3
import uuid
import time
import re

ecs = boto3.client('ecs')
ec2 = boto3.client('ec2')
logs = boto3.client('logs')

def lambda_handler(event, context):
    try:
        http_method = event.get('requestContext', {}).get('http', {}).get('method', 'POST')
        
        if http_method == 'POST':
            session_id = str(uuid.uuid4())[:8]
            flav_api_url = os.environ.get('FLAV_API_URL', 'https://YOUR_API_ID.execute-api.ap-northeast-1.amazonaws.com')
            
            subnets = ec2.describe_subnets(Filters=[{'Name': 'default-for-az', 'Values': ['true']}])['Subnets']
            subnet = subnets[0]
            subnet_id = subnet.get('SubnetId')
            if not subnet_id:
                raise ValueError('SubnetId not found in subnet description')
            
            sgs = ec2.describe_security_groups(Filters=[{'Name': 'group-name', 'Values': ['flav-fargate-sg']}])['SecurityGroups']
            sg = sgs[0]
            sg_id = sg.get('GroupId')
            if not sg_id:
                raise ValueError('SGID not found in subnet description')
            
            print(f"[INFO] Launching Terminal Task in Subnet {subnet_id}...")
            response = ecs.run_task(
                cluster='flav-terminal-cluster',
                taskDefinition='flav-terminal-task',
                launchType='FARGATE',
                networkConfiguration={
                    'awsvpcConfiguration' :{
                        'subnets': [subnet_id],
                        'securityGroups': [sg_id],
                        'assignPublicIp': 'ENABLED'
                    }
                },
                overrides={
                    'containerOverrides': [{
                        'name' : 'flav-terminal',
                        'environment' : [
                            {'name': 'FLAV_API_URL', 'value': flav_api_url},
                            {'name': 'TTYD_TOKEN', 'value': session_id}
                        ]
                    }]
                }
            )
            
            tasks = response.get('tasks', [])
            if not tasks:
                raise RuntimeError('No tasks returned from ecs.run_task')

            task_arn = tasks[0].get('taskArn')
            if not task_arn:
                raise RuntimeError('taskArn missing in ECS task response')
            task_id = task_arn.split('/')[-1]
            print(f"[INFO] Task Launched: {task_id}")
            
            return {
                "statusCode": 202,
                "body": json.dumps({
                    "status": "launching", 
                    "task_id": task_id, 
                    "session_id": session_id,
                    "message": "Fargate is booting. Poll GET /sessions in 45 seconds."
                })
            }
        
        elif http_method == 'GET':
            query = event.get('queryStringParameters', {}) or {}
            task_id = query.get('task_id')
            session_id = query.get('session_id', 'unknown')
            
            if not task_id:
                return {"statusCode": 400, "body": json.dumps({"error": "task_id required"})}
            log_group = "/ecs/flav-terminal"
            log_stream = f"tunnel/tunnel/{task_id}"
            
            try:
                events = logs.get_log_events(logGroupName=log_group, logStreamName=log_stream, startFromHead=True)
                for e in events.get('events', []):
                    match = re.search(r'(https://[a-zA-Z0-9-]+\.trycloudflare\.com)', e['message'])
                    
                    if match:
                        return {
                            "statusCode": 200,
                            "body": json.dumps({
                                "status": "ready",
                                "url": match.group(1),
                                "login_credentials": {"username": session_id, "password": session_id}
                            })
                        }
                
                return {"statusCode": 200, "body": json.dumps({"status": "booting", "message": "Container is running, waiting for Cloudflare Tunnel..."})}
            
            except logs.exceptions.ResourceNotFoundException:
                return {"statusCode": 200, "body": json.dumps({"status": "booting", "message": "Fargate is allocating CPU and pulling the image..."})}
        
    except Exception as e:
        return {"statusCode": 500, "body": json.dumps({"error": str(e)})}     