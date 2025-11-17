import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options

def auto_fill_registration_form(url, first_name="测试", last_name="用户", email="ws0rellvzt@liuzhao.site"):
    chrome_options = Options()
    chrome_options.add_argument('--start-maximized')
    
    driver = webdriver.Chrome(options=chrome_options)
    
    try:
        driver.get(url)
        
        wait = WebDriverWait(driver, 10)
        
        first_name_input = wait.until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "input[placeholder='Your first name']"))
        )
        first_name_input.clear()
        first_name_input.send_keys(first_name)
        
        last_name_input = driver.find_element(By.CSS_SELECTOR, "input[placeholder='Your last name']")
        last_name_input.clear()
        last_name_input.send_keys(last_name)
        
        email_input = driver.find_element(By.CSS_SELECTOR, "input[type='email']")
        if email_input.get_attribute('value') != email:
            email_input.clear()
            email_input.send_keys(email)
        
        checkbox = driver.find_element(By.CSS_SELECTOR, "input[type='checkbox']")
        if not checkbox.is_selected():
            checkbox.click()
        
        print("表单填写完成！")
        print(f"First Name: {first_name}")
        print(f"Last Name: {last_name}")
        print(f"Email: {email}")
        print(f"已勾选服务条款")
        
        time.sleep(2)
        
    except Exception as e:
        print(f"错误: {e}")
    finally:
        input("按Enter键关闭浏览器...")
        driver.quit()

if __name__ == "__main__":
    registration_url = input("请输入注册页面URL: ")
    
    first_name = input("请输入First Name (默认: 测试): ").strip() or "测试"
    last_name = input("请输入Last Name (默认: 用户): ").strip() or "用户"
    email = input("请输入Email (默认: ws0rellvzt@liuzhao.site): ").strip() or "ws0rellvzt@liuzhao.site"
    
    auto_fill_registration_form(registration_url, first_name, last_name, email)
