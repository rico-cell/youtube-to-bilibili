#!/usr/bin/env python3
"""
测试版权类型设置
验证是否正确设置为原创（copyright=1）
"""

from metadata_processor import MetadataProcessor
from utils import get_config

# 测试数据
test_metadata = {
    'title': 'Cursor 2.0 in 20 minutes',
    'description': 'This is a great tutorial about Cursor 2.0.',
    'tags': ['cursor', 'coding', 'tutorial'],
    'categories': ['Education'],
    'uploader': 'Tech Channel',
    'webpage_url': 'https://www.youtube.com/watch?v=test123',
}

def main():
    print("=" * 70)
    print("测试版权类型设置")
    print("=" * 70)
    
    # 初始化处理器
    config = get_config()
    processor = MetadataProcessor(config.config)
    
    # 处理元数据
    print("\n正在处理元数据...")
    bilibili_metadata = processor.process_metadata(test_metadata)
    
    print("\n【处理后的元数据】")
    print(f"标题: {bilibili_metadata['title']}")
    print(f"描述: {bilibili_metadata['desc'][:50]}...")
    print(f"标签: {bilibili_metadata['tag']}")
    print(f"分区ID: {bilibili_metadata['tid']}")
    print(f"版权类型: {bilibili_metadata['copyright']}")
    
    # 验证
    print("\n" + "=" * 70)
    print("验证结果")
    print("=" * 70)
    
    copyright_type = bilibili_metadata['copyright']
    
    if copyright_type == 1:
        print("✓ 版权类型正确: 原创 (copyright=1)")
        print("✓ 可以正常上传到B站")
    elif copyright_type == 2:
        print("✗ 版权类型错误: 转载 (copyright=2)")
        print("✗ 上传会失败，因为缺少转载来源")
    else:
        print(f"✗ 版权类型未知: {copyright_type}")
    
    # 检查是否有source字段
    has_source = 'source' in bilibili_metadata
    if has_source:
        print("✗ 警告: 元数据中包含source字段")
    else:
        print("✓ 已正确移除source字段")
    
    # 检查是否有dynamic字段
    has_dynamic = 'dynamic' in bilibili_metadata
    if has_dynamic:
        print("✗ 警告: 元数据中包含dynamic字段")
    else:
        print("✓ 已正确移除dynamic字段")
    
    print("=" * 70)

if __name__ == "__main__":
    main()





