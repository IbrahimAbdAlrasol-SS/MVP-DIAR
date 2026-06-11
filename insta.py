from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
import requests,time
me = {
        0: {'user': 'user' , 'password': 'password'}, 
        #1: {'user': 'user2' , 'password': 'password2'}, 
        # تكدر تضيف الحسابات 

    }

accounts = ['malakhiraa','merouaneguerouabi.off']
comments = ["test1","test2"]



class InstaBot :
    def __init__(self,user,password) :
        self.driver =  webdriver.Chrome()

        self.user = user
        self.password = password
        self.session = requests.Session()
        self.session.headers ={'user-agent':'Mozilla/5.0 (iPhone; CPU iPhone OS 12_3_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 Instagram 105.0.0.11.118 (iPhone11,8; iOS 12_3_1; en_US; en-US; scale=2.00; 828x1792; 165586599)'}
    
    
    def login (self) :
        try : 
            self.driver.get('https://instagram.com')
            WebDriverWait(self.driver,3600).until(EC.visibility_of_element_located((By.CSS_SELECTOR,'[name="username"]')))
            self.driver.find_element(By.CSS_SELECTOR, '[name="username"]').send_keys(self.user)
            self.driver.find_element(By.CSS_SELECTOR, '[name="password"]').send_keys(self.password)
            self.driver.find_element(By.CSS_SELECTOR, '[type="submit"]').click()
            WebDriverWait(self.driver,3600).until(EC.visibility_of_element_located((By.XPATH,"/html/body/div[1]/section/nav/div[2]/div/div/div[3]/div/div[6]/div[1]/span/img")))
            return True
        except Exception as e :
            print(e)
    
    def post_link(self,target_username) :
        try : 
            cookies = [self.session.cookies.set(c['name'], c['value']) for c in self.driver.get_cookies()]
            response = self.session.get('https://i.instagram.com/api/v1/users/web_profile_info/?username='+target_username).json()
            self.post ='https://instagram.com/p/'+str(response['data']['user']['edge_owner_to_timeline_media']['edges'][0]["node"]["shortcode"])
        except Exception as e :
            print(e)          
    
    def write_comment(self,comment,time_between_comments = 3) :
        try : 
            self.driver.get(self.post)
            WebDriverWait(self.driver,3600).until(EC.visibility_of_element_located((By.XPATH,"/html/body/div[1]/div/div/div/div[1]/div/div/div/div[1]/div[1]/section/main/div[1]/div[1]/article/div/div[2]/div/div[2]/section[1]/span[2]/button"))).click()
            ActionChains(self.driver).send_keys(comment+Keys.ENTER).perform()
            time.sleep(time_between_comments)
        except Exception as e :
            print(e)

for i in me:
    user = me[i]['user']
    password = me[i]['password']
    bot = InstaBot(user=user,password=password)
    if bot.login() == True:
        for account in accounts:
            bot.post_link(target_username=account)
            for comment in comments :
                bot.write_comment(comment=comment,time_between_comments=3)
    
                
                
                    