import time
import hashlib
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager
import subprocess
import platform
import re

class InteractiveCampsiteMonitor:
    def __init__(self):
        self.last_hash = None
        self.setup_driver()
        
    def setup_driver(self):
        """Setup headless Chrome with automatic driver management"""
        print("🔧 Setting up Chrome driver...")
        options = Options()
        #options.add_argument("--headless")
        options.add_argument("--no-sandbox") 
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--window-size=1920,1080")
        options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36")
        
        service = Service(ChromeDriverManager().install())
        self.driver = webdriver.Chrome(service=service, options=options)
        print("✅ Chrome driver ready!")
    
    def search_availability(self, url, arrival_date, nights=2, flexible=False):
        """Navigate to booking page and search for availability"""
        try:
            print(f"🔍 Searching for {nights} nights starting {arrival_date}")
            self.driver.get(url)
            
            WebDriverWait(self.driver, 15).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
            
            # Set arrival date
            try:
                date_field = self.driver.find_element(By.ID, "campingDate")
                date_field.clear()
                date_field.send_keys(arrival_date)
                print(f"✅ Set arrival date: {arrival_date}")
            except Exception as e:
                print(f"❌ Error setting arrival date: {e}")

            # Set length of stay
            try:
                nights_field = self.driver.find_element(By.ID, "lengthOfStay")
                nights_field.clear()
                nights_field.send_keys(str(nights))
                print(f"✅ Set length of stay: {nights} nights")
            except Exception as e:
                print(f"❌ Error setting length of stay: {e}")

            # Set flexible option if requested
            if flexible:
                try:
                    flex_select = Select(self.driver.find_element(By.ID, "campingDateFlex"))
                    flex_select.select_by_value("4w")  # next 4 weeks flexibility
                    print("✅ Selected 'Flexible for next 4 weeks'")
                except Exception as e:
                    print(f"⚠️ Could not set flexible dates: {e}")
            
            # Click the search button using JS click
            try:
                search_button = WebDriverWait(self.driver, 10).until(
                    EC.element_to_be_clickable((By.ID, "search_avail"))
                )
                self.driver.execute_script("arguments[0].click();", search_button)
                print("✅ Clicked search button via JS")
                time.sleep(10)  # wait for results to load
            except Exception as e:
                print(f"❌ Error triggering search: {e}")
                return None
            
            # Grab the results container content
            try:
                results_element = self.driver.find_element(By.CSS_SELECTOR, ".searchSummary")
                results_content = results_element.get_attribute("innerHTML")
                return results_content
            except Exception as e:
                print(f"❌ Error getting results: {e}")
                return None

        except Exception as e:
            print(f"❌ Error in search_availability: {e}")
            return None
    
    def analyze_availability(self, content):
        """Analyze the search results for available campsites"""
        if not content:
            return []

        available_sites = []

        match = re.search(r'(\d+)\s+site\(s\)\s+available', content)
        if match:
            count = int(match.group(1))
            if count > 0:
                available_sites.append(f"{count} sites available")
        
        return available_sites
    
    def content_changed(self, content):
        """Check if availability results have changed"""
        if content is None:
            return False
        
        cleaned_content = re.sub(r'timestamp.*?\d+', '', content)
        cleaned_content = re.sub(r'session.*?[a-f0-9]+', '', cleaned_content)
        
        content_hash = hashlib.md5(cleaned_content.encode()).hexdigest()
        
        if self.last_hash is None:
            self.last_hash = content_hash
            print("📝 Initial availability saved")
            return False
        
        if content_hash != self.last_hash:
            print("🚨 AVAILABILITY CHANGED!")
            self.last_hash = content_hash
            return True
        
        print("✅ No availability changes")
        return False
    
    def send_notification(self, available_sites, url):
        """Send desktop notification about availability"""
        if available_sites:
            title = "🏕️ Campsites Available!"
            message = f"Found {len(available_sites)} available options at Hither Hills!"
        else:
            title = "📅 Booking Page Updated"
            message = "Something changed on the reservation page"
        
        try:
            system = platform.system()
            if system == "Darwin":  # macOS
                subprocess.run([
                    "osascript", "-e", 
                    f'display notification "{message}" with title "{title}"'
                ])
            elif system == "Windows":
                try:
                    subprocess.run([
                        "msg", "*", f"{title}\n{message}"
                    ], timeout=5)
                except:
                    print("📢 ALERT: Check the campsite page!")
            else:  # Linux
                subprocess.run(["notify-send", title, message])
            
            print("📱 Notification sent!")
            
        except Exception as e:
            print(f"❌ Notification failed: {e}")
            print("📢 BEEP BEEP! Something changed!")
            print("\a" * 3)
    
    def monitor_booking_availability(self, url, arrival_date, nights=7, flexible=True, interval_minutes=2):
        print(f"🚀 Starting availability monitor...")
        print(f"📅 Searching for: {arrival_date} ({nights} nights)")
        print(f"🔄 Checking every {interval_minutes} minutes")
        print("Press Ctrl+C to stop\n")
        
        try:
            while True:
                results_content = self.search_availability(url, arrival_date, nights, flexible)
                
                if results_content:
                    available_sites = self.analyze_availability(results_content)
                    
                    if available_sites:
                        print(f"🎉 Found potential availability: {len(available_sites)} matches")
                        for site in available_sites[:5]:
                            print(f"   • {site}")
                    
                    if self.content_changed(results_content):
                        self.send_notification(available_sites, url)
                        print(f"🔗 Check it out: {url}\n")
                else:
                    print("⚠️ Could not get search results")
                
                print(f"💤 Sleeping for {interval_minutes} minutes...\n")
                time.sleep(interval_minutes * 60)
                
        except KeyboardInterrupt:
            print("\n🛑 Monitoring stopped")
        finally:
            self.driver.quit()

def main():
    URL = "https://newyorkstateparks.reserveamerica.com/camping/hither-hills-state-park/r/campgroundDetails.do?contractCode=NY&parkId=297"
    ARRIVAL_DATE = "08/17/2025"  # MM/DD/YYYY
    NIGHTS = 7
    FLEXIBLE = True
    CHECK_INTERVAL = 2  # minutes
    
    print("🏕️ Interactive Campsite Availability Monitor")
    print("=" * 50)
    
    monitor = InteractiveCampsiteMonitor()
    monitor.monitor_booking_availability(
        url=URL,
        arrival_date=ARRIVAL_DATE,
        nights=NIGHTS,
        flexible=FLEXIBLE,
        interval_minutes=CHECK_INTERVAL
    )

if __name__ == "__main__":
    main()
