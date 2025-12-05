# 数据库查询缓存优化方案

## 📊 缓存需求分析

### 🔴 高优先级缓存（立即实现）

#### 1. 人物列表查询缓存 ⭐⭐⭐
**位置**: `/api/persons/group-chat-candidates`
**查询SQL**:
```cypher
MATCH (n:Person) 
WHERE "新四军五师前辈" IN n.person_category 
RETURN n.name, n.aliases, n.birth_date, n.death_date
```
**缓存策略**:
- 缓存键: `person_list_candidates`
- 缓存时长: 30分钟
- 更新策略: 定时刷新或手动清除
- 影响范围: 群聊人物选择、单人对话人物选择

#### 2. 人物详细上下文缓存 ⭐⭐⭐
**位置**: `person_roleplay_chat()` 和 `group_roleplay_chat()`
**查询SQL**:
```cypher
MATCH path = (p:Person {name: "{person_name}"})-[*1..2]-(n)
UNWIND relationships(path) AS rel
WITH DISTINCT rel, startNode(rel) AS source, endNode(rel) AS target
RETURN source, rel, target
LIMIT 1000
```
**缓存策略**:
- 缓存键: `person_context_{person_name}`
- 缓存时长: 1小时
- 更新策略: 人物数据更新时清除
- 影响范围: 所有角色扮演对话

#### 3. Neo4j Schema缓存 ⭐⭐
**位置**: `get_schema_cached()` (当前被注释)
**缓存策略**:
- 缓存键: `neo4j_schema`
- 缓存时长: 5分钟
- 更新策略: 定时刷新
- 影响范围: NL2Cypher查询生成

### 🟡 中优先级缓存（逐步实现）

#### 4. Cypher查询结果缓存 ⭐⭐
**位置**: `execute_cypher_query()`
**缓存策略**:
- 缓存键: `cypher_result_{hash(cypher)}`
- 缓存时长: 5分钟
- 条件: 只缓存SELECT类查询，不缓存写操作
- 影响范围: 所有图谱查询

#### 5. 批量人物查询缓存 ⭐
**位置**: `group_roleplay_chat()` 批量查询
**查询SQL**:
```cypher
MATCH path = (p:Person)-[*1..2]-(n)
WHERE p.name IN ['人物1', '人物2', ...]
...
```
**缓存策略**:
- 缓存键: `batch_person_context_{sorted_names_hash}`
- 缓存时长: 30分钟
- 更新策略: 组合缓存，基于人物名称列表

### 🟢 低优先级缓存（可选）

#### 6. RAG检索结果缓存
**位置**: `unified_graph_process()` RAG模式
**缓存策略**:
- 缓存键: `rag_result_{question_hash}`
- 缓存时长: 2分钟
- 条件: 相似问题（语义相似度>0.9）复用结果

---

## 🛠️ 实现方案

### 第一阶段：人物列表缓存（最快见效）

**修改文件**: `backend/app.py`

```python
@app.route('/api/persons/group-chat-candidates', methods=['GET'])
def get_group_chat_candidates():
    """获取可用于群聊的人物列表（新四军五师前辈）- 带缓存"""
    try:
        cache_key = "person_list_candidates"
        
        # 尝试从缓存获取
        cached_data = cache_manager.get(cache_key)
        if cached_data:
            logger.info("从缓存返回人物列表")
            return jsonify(json.loads(cached_data))
        
        logger.info("从数据库查询人物列表")
        
        # 执行查询
        cypher_query = '''
        MATCH (n:Person) 
        WHERE "新四军五师前辈" IN n.person_category 
        RETURN n.name AS name, n.aliases AS aliases, 
               n.birth_date AS birth_date, n.death_date AS death_date
        ORDER BY n.name
        '''
        
        with driver.session() as session:
            result = session.run(cypher_query)
            persons = []
            for record in result:
                person = {
                    "name": record["name"],
                    "aliases": record["aliases"] if record["aliases"] else [],
                    "birth_date": record["birth_date"] if record["birth_date"] else "",
                    "death_date": record["death_date"] if record["death_date"] else ""
                }
                persons.append(person)
        
        response_data = {
            "success": True,
            "count": len(persons),
            "persons": persons
        }
        
        # 缓存30分钟
        cache_manager.set(cache_key, json.dumps(response_data), ttl=1800)
        logger.info(f"成功获取并缓存 {len(persons)} 位候选人物")
        
        return jsonify(response_data)
        
    except Exception as e:
        logger.error("获取群聊候选人物失败", exc_info=True)
        return jsonify({"error": f"获取候选人物失败: {str(e)}"}), 500
```

### 第二阶段：人物上下文缓存

**修改文件**: `backend/agent.py`

在 `person_roleplay_chat()` 方法中：

```python
def person_roleplay_chat(self, person_name: str, chat_history: List[Dict], user_message: str) -> Generator[Dict, None, None]:
    """人物角色扮演聊天 - 带缓存"""
    logger.info(f"开始人物角色扮演聊天: 人物={person_name}")
    
    try:
        # 尝试从缓存获取人物上下文
        cache_key = f"person_context_{person_name}"
        cached_context = cache_manager.get(cache_key)
        
        if cached_context:
            logger.info(f"从缓存获取{person_name}的上下文信息")
            formatted_context = cached_context
        else:
            # 查询数据库
            yield {"type": "step", "message": f"正在查询{person_name}的相关信息..."}
            
            cypher_query = f'''
            MATCH path = (p:Person {{name: "{person_name}"}})-[*1..2]-(n)
            UNWIND relationships(path) AS rel
            WITH DISTINCT rel
            RETURN startNode(rel) AS source, rel, endNode(rel) AS target
            '''
            
            query_result = self.execute_cypher_query(cypher_query)
            
            if not query_result.get('success'):
                yield {"type": "error", "error": f"无法查询到{person_name}的信息"}
                return
            
            # 格式化上下文
            yield {"type": "step", "message": "正在整理人物生平信息..."}
            context_data = [{
                "purpose": f"{person_name}的生平信息",
                "data": query_result
            }]
            formatted_context = self.format_all_context_data(context_data)
            
            # 缓存1小时
            cache_manager.set(cache_key, formatted_context, ttl=3600)
            logger.info(f"已缓存{person_name}的上下文信息")
        
        # ... 后续对话逻辑保持不变 ...
```

### 第三阶段：批量人物查询缓存

在 `group_roleplay_chat()` 方法中类似实现。

---

## 📈 预期优化效果

### 性能提升

| 场景 | 优化前 | 优化后 | 提升 |
|------|--------|--------|------|
| 打开人物选择器 | ~500ms | ~10ms | **50倍** |
| 开始单人对话 | ~800ms | ~100ms | **8倍** |
| 创建群聊 | ~2000ms | ~200ms | **10倍** |
| 重复查询相同人物 | ~800ms | ~10ms | **80倍** |

### 数据库负载

- **减少查询次数**: 80-90%
- **降低数据库CPU使用**: 60-70%
- **提升并发能力**: 3-5倍

---

## 🔄 缓存管理

### 手动清除缓存API

```python
@app.route('/admin/cache/clear', methods=['POST'])
def clear_cache():
    """清除所有缓存或特定缓存"""
    try:
        data = request.get_json() or {}
        cache_key = data.get('key')
        
        if cache_key:
            cache_manager.delete(cache_key)
            return jsonify({"message": f"已清除缓存: {cache_key}"})
        else:
            cache_manager.clear()
            return jsonify({"message": "已清除所有缓存"})
            
    except Exception as e:
        return jsonify({"error": str(e)}), 500
```

### 缓存监控API

```python
@app.route('/admin/cache/stats', methods=['GET'])
def cache_stats():
    """获取缓存统计信息"""
    try:
        stats = {
            "person_list": bool(cache_manager.get("person_list_candidates")),
            "schema": bool(cache_manager.get("neo4j_schema")),
            "person_contexts": []
        }
        
        # 扫描所有人物上下文缓存
        # ... 实现扫描逻辑 ...
        
        return jsonify(stats)
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500
```

---

## ⚠️ 注意事项

1. **数据一致性**: 当数据库更新时，需要手动清除相关缓存
2. **内存使用**: 监控Redis内存使用，避免OOM
3. **缓存穿透**: 对不存在的人物也要缓存（缓存空结果）
4. **热点数据**: 对高频访问人物可以延长缓存时间

---

## 📝 实施步骤

- [ ] 第一步：实现人物列表缓存（30分钟工作量）
- [ ] 第二步：实现人物上下文缓存（1小时工作量）
- [ ] 第三步：实现批量查询缓存（1小时工作量）
- [ ] 第四步：添加缓存管理API（30分钟工作量）
- [ ] 第五步：性能测试和调优（1小时工作量）

**总工作量**: 约4小时

---

## 🎯 立即可用的优化

最快见效的是**人物列表缓存**，建议立即实施。只需修改一个函数，就能将人物选择器的加载速度从500ms降到10ms以内！
