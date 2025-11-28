# Research URL Analyzer

A powerful tool for analyzing research papers and web content using Claude AI. Supports ArXiv papers, PDFs, websites, and blog posts with interactive follow-up questions and custom prompting.

## Features

- **Multi-format Support**: ArXiv papers, direct PDF URLs, websites, blog posts
- **Custom Prompts**: Use your own analysis prompts or the default research-focused format
- **Interactive Analysis**: Ask follow-up questions with full conversation context
- **Paper Search**: Search for and analyze referenced papers during conversations
- **Visual Interface**: Clean terminal output with colored backgrounds and thinking animations
- **Full Content**: No truncation limits - analyze complete documents

## Quick Start

1. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Set up Claude API**:
   ```bash
   export ANTHROPIC_API_KEY="your-api-key-here"
   ```

3. **Run the analyzer**:
   ```bash
   python url_analyzer.py
   ```

## Usage Examples

### Basic Analysis
```bash
python url_analyzer.py
> https://arxiv.org/abs/2301.00001
```

### Custom Prompt
```bash
python url_analyzer.py --custom-prompt "Analyze this for security vulnerabilities"
```

### Custom Prompt from File
```bash
python url_analyzer.py --custom-prompt-file my_analysis_prompt.txt
```

## Interactive Features

After the initial analysis, you can:

- **Ask follow-up questions**: Get more details about specific aspects
- **Search for papers**: Type `search: paper title` or `search: https://arxiv.org/pdf/xxx` 
- **Save analysis**: Type `save` to save the conversation to a markdown file

### Example Follow-up Commands
```
💬 Ask a follow-up question: What are the limitations?
💬 Ask a follow-up question: How does this compare to prior work?
💬 Ask a follow-up question: search: Rodriguez 2025 cybersecurity framework
💬 Ask a follow-up question: save
```

## Supported Content Types

- **ArXiv Papers**: `https://arxiv.org/abs/2301.00001`
- **PDF URLs**: `https://example.com/paper.pdf` 
- **Research Blogs**: `https://huggingface.co/blog/research-post`
- **Websites**: Any web content with text

## Default Analysis Format

The tool provides a methodology-first analysis:

1. **📝 One-liner**: Brief description of the content
2. **⚙️ How it works**: Step-by-step methodology with techniques, models, and datasets
3. **📊 Key results**: Specific metrics and findings

Additional details available on request:
- Key innovations and impact
- Main insights and findings  
- Limitations and caveats
- Connections to other work

## Custom Prompts

Create your own analysis style:

```bash
# Security focus
python url_analyzer.py --custom-prompt "Analyze this paper for potential security risks and attack vectors"

# Beginner explanation  
python url_analyzer.py --custom-prompt "Explain this paper like I'm new to machine learning"

# Implementation focus
python url_analyzer.py --custom-prompt "Focus on implementation details and code examples"
```

## Configuration

The tool uses Claude's latest models with optimized settings:
- Model: `claude-opus-4-5-20251101`
- Max tokens: 2000 (initial), 1000 (follow-ups)
- Prompt caching enabled for efficiency

## Requirements

- Python 3.7+
- Anthropic API key
- Internet connection

## License

Apache 2.0 License

## Contributing

Contributions welcome! Please ensure code follows the existing style and add tests for new features.