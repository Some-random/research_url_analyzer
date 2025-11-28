#!/usr/bin/env python3
"""
Simple URL analyzer using Claude API.
Takes any URL and provides a decompressed analysis of the content.
"""

import os
import sys
import requests
from anthropic import Anthropic
import arxiv
from urllib.parse import urlparse
import json
import io
import PyPDF2
import time
import threading
try:
    import readline  # Enables arrow key support in input()
except ImportError:
    pass  # readline not available on all systems


def thinking_animation(stop_event):
    """Show a thinking animation while Claude is processing"""
    chars = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
    i = 0
    while not stop_event.is_set():
        sys.stdout.write(f'\r🤖 Claude is thinking {chars[i % len(chars)]} ')
        sys.stdout.flush()
        time.sleep(0.1)
        i += 1
    sys.stdout.write('\r' + ' ' * 50 + '\r')  # Clear the line
    sys.stdout.flush()


class URLAnalyzer:
    """Analyzes any URL content using Claude"""
    
    def __init__(self, api_key: str = None):
        # Use provided API key or get from environment
        if api_key:
            self.client = Anthropic(api_key=api_key)
        else:
            self.client = Anthropic()  # Will use ANTHROPIC_API_KEY env var
    
    def fetch_content(self, url: str) -> dict:
        """Fetch content from URL"""
        
        # Handle ArXiv papers specially
        if 'arxiv.org' in url:
            return self.fetch_arxiv(url)
        
        # Handle PDF files
        elif url.lower().endswith('.pdf'):
            return self.fetch_pdf(url)
        
        # Handle Twitter/X
        elif 'twitter.com' in url or 'x.com' in url:
            # For tweets, we'll need to ask user to paste content
            # since Twitter API requires auth
            return {
                'url': url,
                'type': 'tweet',
                'content': None,
                'needs_paste': True
            }
        
        # For other URLs, try to fetch HTML
        else:
            try:
                headers = {
                    'User-Agent': 'Mozilla/5.0 (compatible; ContentAnalyzer/1.0)'
                }
                response = requests.get(url, headers=headers, timeout=10)
                response.raise_for_status()
                
                return {
                    'url': url,
                    'type': 'article',
                    'content': response.text[:5000000],  # Much bigger limit
                    'needs_paste': False
                }
            except Exception as e:
                print(f"Could not fetch URL directly: {e}")
                return {
                    'url': url,
                    'type': 'unknown',
                    'content': None,
                    'needs_paste': True
                }
    
    def fetch_arxiv(self, url: str) -> dict:
        """Fetch ArXiv paper details"""
        # Extract paper ID
        if 'abs/' in url:
            paper_id = url.split('abs/')[-1].split('v')[0]
        elif 'pdf/' in url:
            paper_id = url.split('pdf/')[-1].replace('.pdf', '').split('v')[0]
        else:
            paper_id = url.split('/')[-1].split('v')[0]
        
        try:
            search = arxiv.Search(id_list=[paper_id])
            paper = next(arxiv.Client().results(search))
            
            return {
                'url': url,
                'type': 'arxiv',
                'title': paper.title,
                'authors': [author.name for author in paper.authors],
                'abstract': paper.summary,
                'needs_paste': False
            }
        except Exception as e:
            print(f"Error fetching ArXiv paper: {e}")
            return {
                'url': url,
                'type': 'arxiv',
                'content': None,
                'needs_paste': True
            }
    
    def fetch_pdf(self, url: str) -> dict:
        """Fetch PDF content from URL"""
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (compatible; ContentAnalyzer/1.0)'
            }
            print(f"📄 Downloading PDF from: {url}")
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()
            
            # Read PDF content
            pdf_file = io.BytesIO(response.content)
            pdf_reader = PyPDF2.PdfReader(pdf_file)
            
            # Extract text from all pages
            text_content = ""
            for page_num, page in enumerate(pdf_reader.pages):
                try:
                    page_text = page.extract_text()
                    text_content += f"\n--- Page {page_num + 1} ---\n{page_text}"
                except Exception as e:
                    print(f"Warning: Could not extract text from page {page_num + 1}: {e}")
            
            # Extract basic metadata
            metadata = pdf_reader.metadata
            title = metadata.get('/Title', 'Unknown') if metadata else 'Unknown'
            author = metadata.get('/Author', 'Unknown') if metadata else 'Unknown'
            
            return {
                'url': url,
                'type': 'pdf',
                'title': title,
                'authors': [author] if author != 'Unknown' else [],
                'content': text_content[:5000000],  # Much bigger limit
                'page_count': len(pdf_reader.pages),
                'needs_paste': False
            }
            
        except Exception as e:
            print(f"Error fetching PDF: {e}")
            return {
                'url': url,
                'type': 'pdf',
                'content': None,
                'needs_paste': True
            }
    
    def create_analysis_prompt(self, content_data: dict, custom_prompt: str = None) -> str:
        """Create the decompression prompt for Claude"""
        
        if custom_prompt:
            base_prompt = custom_prompt + "\n\n---\n\nNow analyze this content:\n\n"
        else:
            base_prompt = """You are an expert at quickly understanding and explaining technical content.
Your task is to decompress this content into a clear, methodologically-focused summary.

Provide your analysis in this EXACT format:

## 📝 ONE-LINER
[What is this in one clear sentence?]

## ⚙️ HOW IT WORKS
1. [Step 1 - describe what they did, including specific technique (e.g. SFT/RL/RLHF), model used, and dataset]
2. [Step 2 - describe what they did, including specific technique, model, and dataset]  
3. [Step 3 - describe what they did, including specific technique, model, and dataset]
[Continue as needed, integrating all methods, models, and datasets into the step descriptions]

## 📊 KEY RESULTS
[What did they achieve? Include specific metrics and numbers. 2-3 sentences]

---

**Want more details?** Ask me about:
- Key innovation and why it matters
- Main insights and findings
- Limitations and caveats
- Connections to other work
- Who should read this

**Search for papers:** Type "search: [paper title]" or "search: [URL]" to analyze referenced papers

---

Now analyze this content:

"""
        
        # Format content based on type
        if content_data['type'] == 'arxiv':
            content_str = f"""
PAPER: {content_data.get('title', 'Unknown')}
AUTHORS: {', '.join(content_data.get('authors', []))}
URL: {content_data['url']}

ABSTRACT:
{content_data.get('abstract', 'Not available')}
"""
        elif content_data['type'] == 'pdf':
            content_str = f"""
PDF DOCUMENT: {content_data.get('title', 'Unknown')}
AUTHORS: {', '.join(content_data.get('authors', []))}
URL: {content_data['url']}
PAGES: {content_data.get('page_count', 'Unknown')}

FULL TEXT CONTENT:
{content_data.get('content', 'Content not available')}
"""
        elif content_data['type'] == 'tweet':
            content_str = f"""
TWEET/THREAD from {content_data['url']}:
{content_data.get('content', 'Content not provided')}
"""
        else:
            # For articles and other content
            content_str = f"""
URL: {content_data['url']}
CONTENT:
{content_data.get('content', 'Content not provided')[:500000]}  # Much bigger limit
"""
        
        return base_prompt + content_str
    
    def analyze(self, url: str, pasted_content: str = None, custom_prompt: str = None) -> str:
        """Main analysis function"""
        
        # Fetch content
        print(f"📥 Fetching content from: {url}")
        content_data = self.fetch_content(url)
        
        # Handle pasted content if needed
        if content_data['needs_paste'] and pasted_content:
            content_data['content'] = pasted_content
        elif content_data['needs_paste'] and not pasted_content:
            return "⚠️  This URL requires manual content paste. Please provide the content."
        
        # Create prompt
        prompt = self.create_analysis_prompt(content_data, custom_prompt)
        
        # Call Claude using the beta API for large context
        print("🤖 Analyzing with Claude...")
        try:
            response = self.client.beta.messages.create(
                model="claude-opus-4-5-20251101",  # Latest Sonnet model
                max_tokens=2000,
                messages=[
                    {"role": "user", "content": prompt}
                ],
                betas=["prompt-caching-2024-07-31"]  # Enable prompt caching for efficiency
            )
            
            return response.content[0].text
            
        except Exception as e:
            return f"❌ Error calling Claude API: {e}"
    
    def search_and_analyze_paper(self, search_term: str, custom_prompt: str = None) -> str:
        """Search for a paper and analyze it"""
        try:
            # Check if user provided a direct URL
            if search_term.startswith('http'):
                paper_url = search_term
                print(f"📄 Analyzing provided URL: {paper_url}")
            else:
                print(f"🔍 To search for papers, I need you to:")
                print(f"1. Go to Google Scholar or arXiv")
                print(f"2. Search for: '{search_term}'")
                print(f"3. Copy the PDF URL of the paper you want")
                print(f"💡 Or you can directly type: search: https://arxiv.org/pdf/2503.14499")
                
                paper_url = input("📎 Paste the PDF/paper URL here (or 'skip'): ").strip()
                
                if paper_url.lower() == 'skip' or not paper_url:
                    return "⏭️ Skipped paper analysis"
            
            # Analyze the paper
            print(f"\n📄 Analyzing paper...")
            referenced_content = self.fetch_content(paper_url)
            
            if referenced_content['needs_paste']:
                return "⚠️ This URL requires manual content paste, which isn't supported in search mode."
            
            referenced_prompt = self.create_analysis_prompt(referenced_content, custom_prompt)
            
            # Show thinking animation
            stop_thinking = threading.Event()
            thinking_thread = threading.Thread(target=thinking_animation, args=(stop_thinking,))
            thinking_thread.start()
            
            try:
                response = self.client.beta.messages.create(
                    model="claude-opus-4-5-20251101",
                    max_tokens=2000,
                    messages=[{"role": "user", "content": referenced_prompt}],
                    betas=["prompt-caching-2024-07-31"]
                )
                result = response.content[0].text
            finally:
                stop_thinking.set()
                thinking_thread.join()
            
            return result
            
        except Exception as e:
            return f"❌ Error analyzing paper: {e}"


def main():
    """Simple CLI interface"""
    
    # Check for help
    if len(sys.argv) > 1 and sys.argv[1] in ['--help', '-h']:
        print("🔍 URL Content Analyzer Usage:")
        print("  python url_analyzer.py                              - Interactive mode with default prompts")
        print("  python url_analyzer.py --custom-prompt \"<prompt>\"    - Use custom prompt string")
        print("  python url_analyzer.py --custom-prompt-file <file>  - Load custom prompt from file")
        print("\nExample custom prompts:")
        print('  --custom-prompt "Analyze this paper for security vulnerabilities"')
        print('  --custom-prompt "Explain this like I\'m a beginner in machine learning"')
        print('  --custom-prompt-file my_custom_analysis_prompt.txt')
        sys.exit(0)
    
    # Check for custom prompt argument
    custom_prompt = None
    if len(sys.argv) > 1:
        if sys.argv[1] == "--custom-prompt" and len(sys.argv) > 2:
            custom_prompt = sys.argv[2]
            print(f"📝 Using custom prompt: {custom_prompt[:100]}...")
        elif sys.argv[1] == "--custom-prompt-file" and len(sys.argv) > 2:
            try:
                with open(sys.argv[2], 'r') as f:
                    custom_prompt = f.read()
                print(f"📄 Loaded custom prompt from: {sys.argv[2]}")
            except Exception as e:
                print(f"❌ Error loading prompt file: {e}")
                sys.exit(1)
    
    # Get API key from environment variable
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    
    if not api_key:
        print("❌ Error: Please set ANTHROPIC_API_KEY environment variable")
        print("\nTo set it, run:")
        print("export ANTHROPIC_API_KEY='your-api-key-here'")
        print("\nOr add it to your ~/.bashrc or ~/.zshrc file")
        sys.exit(1)
    
    analyzer = URLAnalyzer(api_key)
    
    print("🔍 URL Content Analyzer (powered by Claude)")
    print("-" * 60)
    print("Enter a URL to analyze (or 'quit' to exit)")
    print("Supports: ArXiv papers, PDF files, articles, tweets (paste required)")
    if custom_prompt:
        print("🎯 Custom prompt mode: ACTIVE")
    print("-" * 60)
    
    while True:
        print("\n📎 Enter URL:")
        url = input("> ").strip()
        
        if url.lower() in ['quit', 'exit', 'q']:
            print("👋 Goodbye!")
            break
        
        if not url:
            continue
        
        # Check if we need pasted content
        pasted_content = None
        if 'twitter.com' in url or 'x.com' in url:
            print("\n📋 Please paste the tweet content (press Enter twice when done):")
            lines = []
            while True:
                line = input()
                if not line:
                    break
                lines.append(line)
            pasted_content = '\n'.join(lines)
        
        # Fetch content first (to reuse for follow-ups)  
        content_data = analyzer.fetch_content(url)
        if content_data['needs_paste'] and pasted_content:
            content_data['content'] = pasted_content
        elif content_data['needs_paste'] and not pasted_content:
            print("⚠️  This URL requires manual content paste. Please provide the content.")
            continue
        
        # Create the original prompt
        original_prompt = analyzer.create_analysis_prompt(content_data, custom_prompt)
        
        # Get analysis using the prompt (without re-fetching)
        stop_thinking = threading.Event()
        thinking_thread = threading.Thread(target=thinking_animation, args=(stop_thinking,))
        thinking_thread.start()
        
        try:
            response = analyzer.client.beta.messages.create(
                model="claude-opus-4-5-20251101",
                max_tokens=2000,
                messages=[
                    {"role": "user", "content": original_prompt}
                ],
                betas=["prompt-caching-2024-07-31"]
            )
            result = response.content[0].text
        except Exception as e:
            result = f"❌ Error calling Claude API: {e}"
        finally:
            stop_thinking.set()
            thinking_thread.join()
        
        # Display results with full-width gray background
        GRAY_BG = '\033[100m'  # Dark gray background
        WHITE_TEXT = '\033[97m'  # White text
        RESET = '\033[0m'  # Reset colors
        CLEAR_LINE = '\033[K'  # Clear to end of line
        
        print(f"\n{GRAY_BG}{WHITE_TEXT}{'🤖 CLAUDE ANALYSIS'.center(80)}{CLEAR_LINE}{RESET}")
        
        # Split result into lines and apply background to each line
        for line in result.split('\n'):
            print(f"{GRAY_BG}{WHITE_TEXT}{line:<80}{CLEAR_LINE}{RESET}")
        
        print(f"{GRAY_BG}{WHITE_TEXT}{' ' * 80}{CLEAR_LINE}{RESET}")
        print("="*60)
        conversation_history = [
            {"role": "user", "content": original_prompt},
            {"role": "assistant", "content": result}
        ]
        
        # Allow follow-up questions
        while True:
            follow_up = input("\n💬 Ask a follow-up question (or 'done' to finish, 'save' to save): ").strip()
            if follow_up.lower() in ['done', 'exit', 'quit']:
                break
            elif follow_up.lower() == 'save':
                # Create output directory if it doesn't exist
                os.makedirs('out', exist_ok=True)
                
                # Generate filename
                domain = urlparse(url).netloc.replace('.', '_')
                filename = f"analysis_{domain}_{len(os.listdir('out'))}.md"
                filepath = os.path.join('out', filename)
                
                with open(filepath, 'w') as f:
                    f.write(f"# Analysis of {url}\n\n")
                    f.write(result)
                
                print(f"✅ Saved to: {filepath}")
                break
            elif follow_up:
                # Add the follow-up question to conversation history
                conversation_history.append({"role": "user", "content": follow_up})
                
                # Get response with full context
                stop_thinking = threading.Event()
                thinking_thread = threading.Thread(target=thinking_animation, args=(stop_thinking,))
                thinking_thread.start()
                
                try:
                    response = analyzer.client.beta.messages.create(
                        model="claude-opus-4-5-20251101",
                        max_tokens=1000,
                        messages=conversation_history,
                        betas=["prompt-caching-2024-07-31"]
                    )
                    follow_up_result = response.content[0].text
                    
                    # Add assistant response to conversation history
                    conversation_history.append({"role": "assistant", "content": follow_up_result})
                    
                except Exception as e:
                    follow_up_result = f"❌ Error with follow-up: {e}"
                finally:
                    stop_thinking.set()
                    thinking_thread.join()
                
                # Display follow-up with gray background
                GRAY_BG = '\033[100m'  # Dark gray background
                WHITE_TEXT = '\033[97m'  # White text
                RESET = '\033[0m'  # Reset colors
                CLEAR_LINE = '\033[K'  # Clear to end of line
                
                print(f"\n{GRAY_BG}{WHITE_TEXT}{'💬 FOLLOW-UP RESPONSE'.center(80)}{CLEAR_LINE}{RESET}")
                
                # Split result into lines and apply background to each line
                for line in follow_up_result.split('\n'):
                    print(f"{GRAY_BG}{WHITE_TEXT}{line:<80}{CLEAR_LINE}{RESET}")
                
                print(f"{GRAY_BG}{WHITE_TEXT}{' ' * 80}{CLEAR_LINE}{RESET}")
                print("-"*40)
                
                # Check if user wants to search for referenced papers
                if follow_up.lower().startswith("search:"):
                    search_term = follow_up[7:].strip()  # Remove "search:" prefix
                    paper_analysis = analyzer.search_and_analyze_paper(search_term, custom_prompt)
                    
                    # Display the referenced paper analysis with gray background
                    GRAY_BG = '\033[100m'  # Dark gray background
                    WHITE_TEXT = '\033[97m'  # White text
                    RESET = '\033[0m'  # Reset colors
                    CLEAR_LINE = '\033[K'  # Clear to end of line
                    
                    print(f"\n{GRAY_BG}{WHITE_TEXT}{'📄 REFERENCED PAPER ANALYSIS'.center(80)}{CLEAR_LINE}{RESET}")
                    
                    # Split result into lines and apply background to each line
                    for line in paper_analysis.split('\n'):
                        print(f"{GRAY_BG}{WHITE_TEXT}{line:<80}{CLEAR_LINE}{RESET}")
                    
                    print(f"{GRAY_BG}{WHITE_TEXT}{' ' * 80}{CLEAR_LINE}{RESET}")
                    print("-"*40)
        
        # Exit after analyzing one paper
        break


if __name__ == "__main__":
    main()