#!/usr/bin/env python3
"""
测试QQ群信息是否正确添加到视频简介
"""

from metadata_processor import MetadataProcessor
from utils import get_config

# 测试数据1：有描述的情况
test_metadata_1 = {
    'title': 'Cursor 2.0 Tutorial',
    'description': 'This is a great tutorial about Cursor 2.0. Learn how to use it effectively.',
    'tags': ['cursor', 'coding', 'tutorial'],
    'categories': ['Education'],
    'uploader': 'Tech Channel',
}

# 测试数据2：空描述的情况
test_metadata_2 = {
    'title': 'Python Tutorial',
    'description': '',
    'tags': ['python', 'tutorial'],
    'categories': ['Education'],
}

# 测试数据3：没有描述字段
test_metadata_3 = {
    'title': 'JavaScript Guide',
    'tags': ['javascript'],
    'categories': ['Education'],
}

def test_metadata(test_name, metadata):
    print(f"\n{'='*70}")
    print(f"测试：{test_name}")
    print(f"{'='*70}")
    
    config = get_config()
    processor = MetadataProcessor(config.config)
    
    bilibili_metadata = processor.process_metadata(metadata)
    
    print(f"\n【标题】{bilibili_metadata['title']}")
    print(f"\n【简介】")
    print(bilibili_metadata['desc'])
    
    # 验证QQ群信息
    desc = bilibili_metadata['desc']
    has_qq_group = '1072949174' in desc
    is_at_start = desc.startswith('🎯 交流群')
    
    print(f"\n{'='*70}")
    print(f"验证结果：")
    print(f"  ✓ 包含QQ群号：{has_qq_group}")
    print(f"  ✓ QQ群在开头：{is_at_start}")
    
    if has_qq_group and is_at_start:
        print(f"  ✅ 测试通过！")
        return True
    else:
        print(f"  ❌ 测试失败！")
        return False

def main():
    print("="*70)
    print("测试QQ群信息自动添加功能")
    print("="*70)
    
    results = []
    
    # 测试1：有描述
    results.append(test_metadata("有描述的视频", test_metadata_1))
    
    # 测试2：空描述
    results.append(test_metadata("空描述的视频", test_metadata_2))
    
    # 测试3：无描述字段
    results.append(test_metadata("无描述字段的视频", test_metadata_3))
    
    # 总结
    print(f"\n{'='*70}")
    print(f"总结")
    print(f"{'='*70}")
    passed = sum(results)
    total = len(results)
    print(f"通过测试：{passed}/{total}")
    
    if passed == total:
        print("✅ 所有测试通过！QQ群信息已成功添加到所有视频简介开头。")
    else:
        print("❌ 部分测试失败，请检查代码。")

if __name__ == "__main__":
    main()





