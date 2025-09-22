import requests
import sys
import json
from datetime import datetime

class RPGMasterAPITester:
    def __init__(self, base_url="https://rpgmaster-auto.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.tests_run = 0
        self.tests_passed = 0
        self.created_character_id = None
        self.created_campaign_id = None

    def run_test(self, name, method, endpoint, expected_status, data=None, headers=None):
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}"
        if headers is None:
            headers = {'Content-Type': 'application/json'}

        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, timeout=30)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=headers, timeout=30)
            elif method == 'PUT':
                response = requests.put(url, json=data, headers=headers, timeout=30)
            elif method == 'DELETE':
                response = requests.delete(url, headers=headers, timeout=30)

            success = response.status_code == expected_status
            if success:
                self.tests_passed += 1
                print(f"✅ Passed - Status: {response.status_code}")
                try:
                    response_data = response.json()
                    if isinstance(response_data, dict) and len(str(response_data)) < 500:
                        print(f"   Response: {json.dumps(response_data, indent=2)}")
                    elif isinstance(response_data, list):
                        print(f"   Response: List with {len(response_data)} items")
                    return True, response_data
                except:
                    return True, {}
            else:
                print(f"❌ Failed - Expected {expected_status}, got {response.status_code}")
                try:
                    error_data = response.json()
                    print(f"   Error: {error_data}")
                except:
                    print(f"   Error: {response.text}")
                return False, {}

        except requests.exceptions.Timeout:
            print(f"❌ Failed - Request timeout (30s)")
            return False, {}
        except requests.exceptions.ConnectionError:
            print(f"❌ Failed - Connection error")
            return False, {}
        except Exception as e:
            print(f"❌ Failed - Error: {str(e)}")
            return False, {}

    def test_character_creation(self):
        """Test character creation endpoint"""
        character_data = {
            "player_name": f"Test Player {datetime.now().strftime('%H%M%S')}",
            "character_name": f"Test Hero {datetime.now().strftime('%H%M%S')}",
            "character_class": "Guerreiro",
            "backstory": "A brave warrior from the northern lands."
        }
        
        success, response = self.run_test(
            "Create Character",
            "POST",
            "characters",
            200,
            data=character_data
        )
        
        if success and 'id' in response:
            self.created_character_id = response['id']
            print(f"   Created character ID: {self.created_character_id}")
            return True
        return False

    def test_get_characters(self):
        """Test getting all characters"""
        success, response = self.run_test(
            "Get All Characters",
            "GET",
            "characters",
            200
        )
        return success

    def test_get_character_by_id(self):
        """Test getting specific character"""
        if not self.created_character_id:
            print("❌ Skipping - No character ID available")
            return False
            
        success, response = self.run_test(
            "Get Character by ID",
            "GET",
            f"characters/{self.created_character_id}",
            200
        )
        return success

    def test_campaign_creation(self):
        """Test campaign creation endpoint"""
        campaign_data = {
            "name": f"Test Campaign {datetime.now().strftime('%H%M%S')}",
            "description": "A test campaign for API testing",
            "theme": "D&D",
            "difficulty": "Médio",
            "dm_name": "Test DM",
            "max_players": 4
        }
        
        success, response = self.run_test(
            "Create Campaign",
            "POST",
            "campaigns",
            200,
            data=campaign_data
        )
        
        if success and 'id' in response:
            self.created_campaign_id = response['id']
            print(f"   Created campaign ID: {self.created_campaign_id}")
            return True
        return False

    def test_get_campaigns(self):
        """Test getting all campaigns"""
        success, response = self.run_test(
            "Get All Campaigns",
            "GET",
            "campaigns",
            200
        )
        return success

    def test_get_campaign_by_id(self):
        """Test getting specific campaign"""
        if not self.created_campaign_id:
            print("❌ Skipping - No campaign ID available")
            return False
            
        success, response = self.run_test(
            "Get Campaign by ID",
            "GET",
            f"campaigns/{self.created_campaign_id}",
            200
        )
        return success

    def test_dice_rolling(self):
        """Test dice rolling endpoint"""
        dice_data = {
            "dice_type": 20,
            "num_dice": 1,
            "modifier": 2,
            "character_id": self.created_character_id,
            "action": "Attack roll"
        }
        
        success, response = self.run_test(
            "Roll Dice (d20)",
            "POST",
            "dice/roll",
            200,
            data=dice_data
        )
        
        if success:
            # Test different dice types
            for dice_type in [4, 6, 8, 10, 12]:
                dice_data["dice_type"] = dice_type
                self.run_test(
                    f"Roll Dice (d{dice_type})",
                    "POST",
                    "dice/roll",
                    200,
                    data=dice_data
                )
        
        return success

    def test_ai_master(self):
        """Test AI master endpoint"""
        if not self.created_campaign_id:
            print("❌ Skipping AI Master test - No campaign ID available")
            return False
            
        ai_request = {
            "message": "I want to explore the ancient ruins ahead.",
            "campaign_id": self.created_campaign_id,
            "character_id": self.created_character_id,
            "action_type": "exploration"
        }
        
        print("⏳ Testing AI Master (this may take a few seconds)...")
        success, response = self.run_test(
            "AI Master Response",
            "POST",
            "ai/master",
            200,
            data=ai_request
        )
        
        if success and 'response' in response:
            print(f"   AI Response length: {len(response['response'])} characters")
            if len(response['response']) > 10:
                print("✅ AI Master is generating responses")
            else:
                print("⚠️  AI Master response seems too short")
        
        return success

    def test_game_sessions(self):
        """Test game session endpoints"""
        if not self.created_campaign_id:
            print("❌ Skipping Game Session test - No campaign ID available")
            return False
            
        # Create game session
        success, response = self.run_test(
            "Create Game Session",
            "POST",
            f"sessions?campaign_id={self.created_campaign_id}",
            200
        )
        
        if success:
            # Get campaign sessions
            self.run_test(
                "Get Campaign Sessions",
                "GET",
                f"sessions/{self.created_campaign_id}",
                200
            )
        
        return success

def main():
    print("🎲 RPG Master API Testing Suite")
    print("=" * 50)
    
    tester = RPGMasterAPITester()
    
    # Test sequence
    tests = [
        ("Character Creation", tester.test_character_creation),
        ("Get Characters", tester.test_get_characters),
        ("Get Character by ID", tester.test_get_character_by_id),
        ("Campaign Creation", tester.test_campaign_creation),
        ("Get Campaigns", tester.test_get_campaigns),
        ("Get Campaign by ID", tester.test_get_campaign_by_id),
        ("Dice Rolling", tester.test_dice_rolling),
        ("Game Sessions", tester.test_game_sessions),
        ("AI Master", tester.test_ai_master),
    ]
    
    for test_name, test_func in tests:
        print(f"\n{'='*20} {test_name} {'='*20}")
        try:
            test_func()
        except Exception as e:
            print(f"❌ Test {test_name} failed with exception: {str(e)}")
    
    # Print final results
    print(f"\n{'='*50}")
    print(f"📊 FINAL RESULTS")
    print(f"Tests passed: {tester.tests_passed}/{tester.tests_run}")
    print(f"Success rate: {(tester.tests_passed/tester.tests_run*100):.1f}%" if tester.tests_run > 0 else "No tests run")
    
    if tester.tests_passed == tester.tests_run:
        print("🎉 All tests passed!")
        return 0
    else:
        print("⚠️  Some tests failed - check logs above")
        return 1

if __name__ == "__main__":
    sys.exit(main())