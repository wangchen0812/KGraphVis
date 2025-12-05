"""
测试新的格式化方案
"""
import sys
sys.path.append('.')

from agent import OptimizedIntelligentAgent
# from transformers import AutoTokenizer

# tokenizer = AutoTokenizer.from_pretrained("deepseek-ai/deepseek-llm-7b-base")

def test_format_person_info():
    """测试人物信息格式化"""
    agent = OptimizedIntelligentAgent()
    
    # 测试人物
    test_person = "李先念"
    
    print(f"正在测试 {test_person} 的信息格式化...")
    print("=" * 80)
    
    # 查询人物信息
    cypher_query = f"""
    // 1. 查询所有直接相关的信息 (1跳)
    MATCH (p:Person)-[r1]-(n1)
    WHERE p.name = "{test_person}" AND NOT n1.name = "{test_person}"
    RETURN startNode(r1) AS source, r1 AS rel, endNode(r1) AS target

    UNION

    // 2. 查询所有间接相关人物（两跳）路径中的关系
    MATCH path = (p:Person {{name: "{test_person}"}})-[*2]-(n2:Person)
    WHERE length(path) = 2 AND n2.name <> "{test_person}"
    UNWIND relationships(path) AS rel_indirect
    RETURN startNode(rel_indirect) AS source, rel_indirect AS rel, endNode(rel_indirect) AS target
    """
    
    print("\n执行查询...")
    query_result = agent.execute_cypher_query(cypher_query)
    
    if not query_result.get('success'):
        print(f"❌ 查询失败: {query_result.get('error')}")
        return
    
    print(f"✓ 查询成功，返回 {len(query_result.get('data', {}).get('nodes', []))} 个节点")
    
    # 格式化数据
    context_data = [{
        "purpose": f"{test_person}的生平信息",
        "data": query_result
    }]
    
    print("\n格式化结果:")
    print("-" * 80)
    formatted_output = agent.format_all_context_data(context_data)
    print(formatted_output)
    print("-" * 80)
    
    # 统计信息
    lines = formatted_output.split('\n')
    print(f"\n📊 统计信息:")
    print(f"  总行数: {len(lines)}")
    print(f"  时间段数: {formatted_output.count('**') - 1}")  # 减去姓名标题
    print(f"  事件数: {formatted_output.count('  •')}")
    print(f"  战役数: {len([line for line in lines if line.strip().startswith('**') and ('战役' in line or '战斗' in line)])}")
    
    
    # 增加总字符数统计
    print(f"  总字符数: {len(formatted_output)}")
    # 增加token数统计（假设中文每字1 token，英文每词1 token，粗略估算）
    # tokenizer = AutoTokenizer.from_pretrained("deepseek-ai/deepseek-llm-7b-base")
    # text = formatted_output  # 你的文本
    # total_tokens = len(tokenizer.encode(text))
    # print(f"  估算token数: {total_tokens}")
        
    # 检查是否有重复的时间段标题
    time_periods = [line.strip() for line in lines if line.strip().startswith('**') and '时期' in line]
    if len(time_periods) != len(set(time_periods)):
        print("  ⚠️ 警告: 存在重复的时间段标题")
    else:
        print("  ✓ 无重复时间段")

def test_multiple_persons():
    """测试多个人物"""
    agent = OptimizedIntelligentAgent()
    
    test_persons = ["任质斌", "李先念", "陈少敏"]
    
    for person in test_persons:
        print(f"\n{'='*80}")
        print(f"测试人物: {person}")
        print('='*80)
        
        cypher_query = f'MATCH (p:Person {{name: "{person}"}})-[r]-(n) RETURN p, r, n LIMIT 100'
        query_result = agent.execute_cypher_query(cypher_query)
        
        if query_result.get('success'):
            context_data = [{
                "purpose": f"{person}的生平信息",
                "data": query_result
            }]
            
            formatted_output = agent.format_all_context_data(context_data)
            
            # 只显示前30行
            lines = formatted_output.split('\n')[:30]
            print('\n'.join(lines))
            
            # if len(formatted_output.split('\n')) > 30:
                # print(f"... (省略 {len(formatted_output.split('\n')) - 30} 行)")

if __name__ == "__main__":
    print("🚀 开始测试新的格式化方案\n")
    
    # 测试单个人物
    test_format_person_info()
    
    # 测试多个人物
    # test_multiple_persons()
    
    print("\n✅ 测试完成")
