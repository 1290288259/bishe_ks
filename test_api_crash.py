import urllib.request
import json
import urllib.error

BASE_URL = "http://127.0.0.1:5000/api"

def make_request(url, method='GET', data=None, headers=None):
    if headers is None:
        headers = {}
    
    if data:
        data = json.dumps(data).encode('utf-8')
        headers['Content-Type'] = 'application/json'
        
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req) as response:
            return response.status, response.read().decode('utf-8')
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8')
    except Exception as e:
        return None, str(e)

def test_api():
    print("Testing Login (hospital1)...")
    login_data = {"username": "hospital1", "password": "123456"}
    status, resp = make_request(f"{BASE_URL}/auth/login", method='POST', data=login_data)
    print(f"Login Status: {status}")
    
    token = None
    if status == 200:
        token = json.loads(resp).get('access_token')
        print("Login Successful.")
    else:
        print(f"Login Response: {resp}")
        print("Trying to register new admin...")
        reg_data = {"username": "debug_admin_crash", "password": "123456", "role": "admin"}
        make_request(f"{BASE_URL}/auth/register", method='POST', data=reg_data)
        login_data = {"username": "debug_admin_crash", "password": "123456"}
        status, resp = make_request(f"{BASE_URL}/auth/login", method='POST', data=login_data)
        if status == 200:
             token = json.loads(resp).get('access_token')
             print("New Admin Login Successful.")
        else:
             print("Login failed completely.")
             return

    headers = {"Authorization": f"Bearer {token}"}
    print("\nTesting Get Data List...")
    status, resp = make_request(f"{BASE_URL}/data", headers=headers)
    print(f"Get Data Status: {status}")
    if status == 200:
        data = json.loads(resp)
        print(f"Total records: {data.get('total')}")
        if data.get('data') and len(data.get('data')) > 0:
             print(f"First record ID: {data.get('data')[0].get('id')}")
    else:
        print(f"Get Data Error: {resp}")

if __name__ == "__main__":
    test_api()
