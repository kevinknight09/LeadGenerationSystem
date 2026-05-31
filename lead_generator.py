import time
import argparse
import re
from datetime import datetime
from urllib.parse import urlparse

import requests
import pandas as pd
from bs4 import BeautifulSoup
from ddgs import DDGS

# List of common directory sites to ignore (we want actual businesses)
DIRECTORIES = ['yelp.com', 'angi.com', 'homeadvisor.com', 'bbb.org', 'thumbtack.com', 'yellowpages.com', 'houzz.com', 'expertise.com', 'porch.com', 'facebook.com', 'linkedin.com']

def search_businesses(query, max_results=20):
    """
    Search for businesses using DuckDuckGo search.
    """
    print(f"[*] Searching DuckDuckGo for: {query}")
    businesses = []
    
    try:
        ddgs = DDGS()
        # We use text search, but append some keywords to try to get local sites
        results = ddgs.text(f"{query} -site:yelp.com -site:angi.com", max_results=max_results * 2)
        
        for r in results:
                url = r.get('href', '')
                domain = urlparse(url).netloc.lower().replace('www.', '')
                
                # Filter out directories
                if any(directory in domain for directory in DIRECTORIES):
                    continue
                    
                businesses.append({
                    'name': r.get('title', 'Unknown').split('-')[0].split('|')[0].strip(),
                    'website': url,
                    'snippet': r.get('body', '')
                })
                
                if len(businesses) >= max_results:
                    break
    except Exception as e:
        print(f"[!] Error during DuckDuckGo search: {e}")
        
    return businesses

def extract_emails_from_html(html_content):
    """
    Use Regex to find emails in HTML text.
    """
    emails = set()
    # Find mailto links
    soup = BeautifulSoup(html_content, 'html.parser')
    for a in soup.find_all('a', href=True):
        if a['href'].startswith('mailto:'):
            emails.add(a['href'].replace('mailto:', '').split('?')[0].strip())
            
    # Regex fallback on raw text
    text = soup.get_text()
    regex = r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+'
    found = re.findall(regex, text)
    for e in found:
        # filter out common fake/image emails
        if not e.endswith(('png', 'jpg', 'jpeg', 'gif', 'webp', 'wixpress.com')):
            emails.add(e)
            
    return list(emails)

def evaluate_website(website_url):
    """
    Scrape the website to check for SEO issues and find emails.
    Returns (is_target, reason, emails)
    """
    print(f"    [*] Evaluating {website_url}")
    
    is_target = False
    reason = ""
    emails = []
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36'
    }
    
    start_time = time.time()
    try:
        response = requests.get(website_url, headers=headers, timeout=10)
        load_time = time.time() - start_time
        
        if response.status_code != 200:
            return True, f"HTTP Error {response.status_code}", []
            
        html = response.text
        soup = BeautifulSoup(html, 'html.parser')
        
        # 1. Extract Emails
        emails = extract_emails_from_html(html)
        
        # 2. Check for Basic SEO
        h1_tag = soup.find('h1')
        meta_desc = soup.find('meta', attrs={'name': 'description'})
        
        if not h1_tag:
            is_target = True
            reason = "Missing H1 Tag (Poor SEO)"
        elif not meta_desc or not meta_desc.get('content'):
            is_target = True
            reason = "Missing Meta Description (Poor SEO)"
        elif load_time > 4.0:
            is_target = True
            reason = f"Slow Load Time ({load_time:.1f}s)"
        else:
            reason = "Seems okay (Basic checks passed)"
            
    except requests.RequestException as e:
        is_target = True
        reason = f"Website unreachable or timed out"
        
    return is_target, reason, emails

def main():
    parser = argparse.ArgumentParser(description="Free Automated Lead Generation Script")
    parser.add_argument('query', type=str, help='Search query (e.g., "Plumbers in Austin, TX")')
    parser.add_argument('--limit', type=int, default=20, help='Maximum number of businesses to evaluate')
    args = parser.parse_args()

    print(f"Starting FREE Lead Generation for: '{args.query}' (Max initial checks: {args.limit})")
    
    initial_results = search_businesses(args.query, max_results=args.limit)
    print(f"[*] Found {len(initial_results)} potential business websites to evaluate.\n")
    
    qualified_leads = []
    
    for place in initial_results:
        name = place.get('name')
        website = place.get('website')
        
        print(f"Business: {name}")
        
        # Delay to avoid getting blocked by servers
        time.sleep(2)
        
        is_target, reason, emails = evaluate_website(website)
        
        if is_target:
            print(f"    [+] QUALIFIED: {reason}")
            if emails:
                print(f"    [+] Found Emails: {', '.join(emails)}")
            else:
                print("    [-] No emails found on site.")
                
            qualified_leads.append({
                'Business': name,
                'Website': website,
                'Reason': reason,
                'Email': ', '.join(emails) if emails else 'Unknown'
            })
        else:
            print(f"    [-] Not qualified: {reason}")
            
        print("-" * 40)
        
    # Save results
    if qualified_leads:
        df = pd.DataFrame(qualified_leads)
        date_str = datetime.now().strftime("%Y_%m_%d")
        filename = f"leads_{date_str}.csv"
        
        df = df[['Business', 'Website', 'Email', 'Reason']]
        
        df.to_csv(filename, index=False)
        print(f"\n[+] SUCCESS! Found {len(qualified_leads)} qualified leads.")
        print(f"[+] Saved to: {filename}")
    else:
        print("\n[-] No qualified leads found in this batch.")

if __name__ == "__main__":
    main()
