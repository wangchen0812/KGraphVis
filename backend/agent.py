import openai
import re
import json
import logging
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import List, Dict, Any, Generator, Tuple

# 导入Neo4j图类型中缺失的模块
from neo4j.graph import Node, Relationship, Path

from config import config
from cache import cache_manager
from neo4j_driver import driver
from utils import generate_cache_key, process_graph_result, process_table_result

logger = logging.getLogger(__name__)

# 初始化AI客户端
client = openai.OpenAI(
    api_key=config.AI_API_KEY,
    base_url=config.AI_BASE_URL
)
logger.info(f"AI客户端已初始化: Provider={config.AI_PROVIDER}, Model={config.AI_MODEL}")

# 用于并行任务的线程池
executor = ThreadPoolExecutor(max_workers=config.MAX_WORKERS)

class OptimizedIntelligentAgent:
    def __init__(self):
        self.conversation_history = []
        self._schema_cache = None
        self._schema_cache_time = None
    
    def call_llm(self, messages: List[Dict], stream: bool = False, **kwargs):
        """调用大型语言模型"""
        try:
            # 构建参数并确保 max_tokens 在 LLM 允许范围内（避免传入过大值）
            max_tokens = kwargs.pop("max_tokens", None)
            if max_tokens is None:
                max_tokens = getattr(config, 'AI_MAX_TOKENS', None)

            # 如果配置中仍然没有，使用一个安全默认
            if max_tokens is None:
                max_tokens = 2048

            # 强制限制到 [1, 8192]（OpenAI/兼容提供商允许的范围）
            try:
                max_tokens = int(max_tokens)
            except Exception:
                max_tokens = 8192

            if max_tokens < 1:
                max_tokens = 1
            if max_tokens > 8192:
                logger.warning(f"max_tokens ({max_tokens}) 超出允许范围，已降级到 8192")
                max_tokens = 8192

            params = {
                "model": config.AI_MODEL,
                "messages": messages,
                "temperature": config.AI_TEMPERATURE,
                "max_tokens": max_tokens,
                "stream": stream
            }
            params.update(kwargs)

            return client.chat.completions.create(**params)
        except Exception as e:
            logger.error(f"LLM调用失败: {e}")
            raise

#     def get_schema_cached(self) -> Dict:
#         """获取带有内存缓存优化的缓存Schema"""
#         if (self._schema_cache and self._schema_cache_time and 
#             (datetime.now() - self._schema_cache_time).seconds < 300):
#             return self._schema_cache
            
#         cache_key = "neo4j_schema"
#         cached_schema = cache_manager.get(cache_key)
#         if cached_schema:
#             schema = json.loads(cached_schema)
#             self._schema_cache = schema
#             self._schema_cache_time = datetime.now()
#             return schema
        
#         try:
#             logger.info("正在从数据库获取Schema")
#             with driver.session() as session:
#                 node_query = """
#                 CALL db.labels() YIELD label
# CALL {
#   WITH label
#   MATCH (n) 
#   WHERE ANY(l IN labels(n) WHERE l = label)
#   WITH n
#   RETURN n
# }
# WITH label, n
# UNWIND keys(n) AS propertyKey
# WITH label, propertyKey, 
#      apoc.meta.cypher.type(n[propertyKey]) AS dataType,
#      n[propertyKey] AS exampleValue
# WHERE exampleValue IS NOT NULL
# RETURN label AS nodeLabel,
#        propertyKey AS propertyName,
#        dataType AS dataType,
#        COLLECT(DISTINCT exampleValue)[..3] AS exampleValues,
#        COUNT(*) AS valueCount
# ORDER BY nodeLabel, propertyName
#                 """
#                 rel_query = """
#                 CALL db.relationshipTypes() YIELD relationshipType
# CALL {
#   WITH relationshipType
#   MATCH ()-[r]-()
#   WHERE type(r) = relationshipType
#   WITH r
#   RETURN r
# }
# WITH relationshipType, r
# UNWIND keys(r) AS propertyKey
# WITH relationshipType, propertyKey, 
#      apoc.meta.cypher.type(r[propertyKey]) AS dataType,
#      r[propertyKey] AS exampleValue
# WHERE exampleValue IS NOT NULL
# RETURN relationshipType AS relationshipType,
#        propertyKey AS propertyName,
#        dataType AS dataType,
#        COLLECT(DISTINCT exampleValue)[..3] AS exampleValues,
#        COUNT(*) AS valueCount
# ORDER BY relationshipType, propertyName
#                 """
#                 try:
#                     node_result = list(session.run(node_query))
#                     rel_result = list(session.run(rel_query))
#                 except:
#                     simple_node_query = "CALL db.labels() YIELD label RETURN label, [] as all_keys"
#                     simple_rel_query = "CALL db.relationshipTypes() YIELD relationshipType RETURN relationshipType, [] as all_keys"
#                     node_result = list(session.run(simple_node_query))
#                     rel_result = list(session.run(simple_rel_query))
                
#                 schema = {
#                     "nodes": {record["nodeLabel"]: record for record in node_result},
#                     "relationships": {record["relationshipType"]: record for record in rel_result}
#                 }
                
#                 cache_manager.set(cache_key, json.dumps(schema, ensure_ascii=False), config.SCHEMA_CACHE_TTL)
#                 self._schema_cache = schema
#                 self._schema_cache_time = datetime.now()
                
#                 return schema
#         except Exception as e:
#             logger.error(f"获取Schema失败: {e}")
#             raise

    def get_schema_cached(self) -> Dict:
        """获取带有内存缓存优化的缓存Schema"""
        if (self._schema_cache and self._schema_cache_time and 
            (datetime.now() - self._schema_cache_time).seconds < 300):
            return self._schema_cache
            
        cache_key = "neo4j_schema"
        cached_schema = cache_manager.get(cache_key)
        if cached_schema:
            schema = json.loads(cached_schema)
            self._schema_cache = schema
            self._schema_cache_time = datetime.now()
            return schema
        
        try:
            logger.info("正在从数据库获取Schema")
            with driver.session() as session:
                node_query = """
                CALL db.labels() YIELD label
    CALL {
    WITH label
    MATCH (n) 
    WHERE ANY(l IN labels(n) WHERE l = label)
    WITH n
    RETURN n
    }
    WITH label, n
    UNWIND keys(n) AS propertyKey
    WITH label, propertyKey, 
        apoc.meta.cypher.type(n[propertyKey]) AS dataType,
        n[propertyKey] AS exampleValue
    WHERE exampleValue IS NOT NULL
    RETURN label AS nodeLabel,
        propertyKey AS propertyName,
        dataType AS dataType,
        COLLECT(DISTINCT exampleValue)[..3] AS exampleValues,
        COUNT(*) AS valueCount
    ORDER BY nodeLabel, propertyName
                """
                rel_query = """
                CALL db.relationshipTypes() YIELD relationshipType
    CALL {
    WITH relationshipType
    MATCH ()-[r]-()
    WHERE type(r) = relationshipType
    WITH r
    RETURN r
    }
    WITH relationshipType, r
    UNWIND keys(r) AS propertyKey
    WITH relationshipType, propertyKey, 
        apoc.meta.cypher.type(r[propertyKey]) AS dataType,
        r[propertyKey] AS exampleValue
    WHERE exampleValue IS NOT NULL
    RETURN relationshipType AS relationshipType,
        propertyKey AS propertyName,
        dataType AS dataType,
        COLLECT(DISTINCT exampleValue)[..3] AS exampleValues,
        COUNT(*) AS valueCount
    ORDER BY relationshipType, propertyName
                """
                try:
                    node_result = list(session.run(node_query))
                    rel_result = list(session.run(rel_query))
                except Exception as query_error:
                    logger.warning(f"详细Schema查询失败，使用简化查询: {query_error}")
                    simple_node_query = "CALL db.labels() YIELD label RETURN label, [] as all_keys"
                    simple_rel_query = "CALL db.relationshipTypes() YIELD relationshipType RETURN relationshipType, [] as all_keys"
                    node_result = list(session.run(simple_node_query))
                    rel_result = list(session.run(simple_rel_query))
                
                # 自定义JSON序列化器处理Neo4j特殊类型
                def neo4j_json_serializer(obj):
                    """处理Neo4j特殊数据类型的JSON序列化"""
                    if hasattr(obj, 'isoformat'):
                        # 处理DateTime、Date、Time等时间类型
                        return obj.isoformat()
                    elif isinstance(obj, (bytes, bytearray)):
                        # 处理二进制数据
                        return obj.hex()
                    elif hasattr(obj, '__str__'):
                        # 处理其他Neo4j特殊类型
                        return str(obj)
                    else:
                        # 默认处理，如果还是无法序列化会抛出异常
                        return obj
                
                # 修复：正确聚合节点属性，并处理特殊数据类型
                nodes_schema = {}
                for record in node_result:
                    node_label = record["nodeLabel"]
                    if node_label not in nodes_schema:
                        nodes_schema[node_label] = {
                            "nodeLabel": node_label,
                            "properties": []
                        }
                    
                    # 处理exampleValues中的特殊数据类型
                    example_values = record["exampleValues"]
                    serialized_example_values = []
                    for value in example_values:
                        try:
                            # 尝试序列化每个值
                            serialized_value = neo4j_json_serializer(value)
                            serialized_example_values.append(serialized_value)
                        except Exception as e:
                            logger.warning(f"无法序列化示例值 {value}: {e}")
                            serialized_example_values.append(str(value))
                    
                    # 添加属性到列表中
                    property_info = {
                        "propertyName": record["propertyName"],
                        "dataType": record["dataType"],
                        "exampleValues": serialized_example_values,
                        "valueCount": int(record["valueCount"])  # 确保数值类型可序列化
                    }
                    nodes_schema[node_label]["properties"].append(property_info)
                
                # 修复：正确聚合关系属性，并处理特殊数据类型
                relationships_schema = {}
                for record in rel_result:
                    rel_type = record["relationshipType"]
                    if rel_type not in relationships_schema:
                        relationships_schema[rel_type] = {
                            "relationshipType": rel_type,
                            "properties": []
                        }
                    
                    # 处理exampleValues中的特殊数据类型
                    example_values = record["exampleValues"]
                    serialized_example_values = []
                    for value in example_values:
                        try:
                            # 尝试序列化每个值
                            serialized_value = neo4j_json_serializer(value)
                            serialized_example_values.append(serialized_value)
                        except Exception as e:
                            logger.warning(f"无法序列化示例值 {value}: {e}")
                            serialized_example_values.append(str(value))
                    
                    # 添加属性到列表中
                    property_info = {
                        "propertyName": record["propertyName"],
                        "dataType": record["dataType"],
                        "exampleValues": serialized_example_values,
                        "valueCount": int(record["valueCount"])  # 确保数值类型可序列化
                    }
                    relationships_schema[rel_type]["properties"].append(property_info)
                
                schema = {
                    "nodes": nodes_schema,
                    "relationships": relationships_schema
                }
                
                # 记录调试信息
                total_node_properties = sum(len(node_data["properties"]) for node_data in nodes_schema.values())
                total_rel_properties = sum(len(rel_data["properties"]) for rel_data in relationships_schema.values())
                logger.info(f"Schema获取完成: {len(nodes_schema)}种节点类型, {total_node_properties}个节点属性, "
                        f"{len(relationships_schema)}种关系类型, {total_rel_properties}个关系属性")
                
                # 使用自定义序列化器缓存Schema
                try:
                    serialized_schema = json.dumps(schema, default=neo4j_json_serializer, ensure_ascii=False)
                    cache_manager.set(cache_key, serialized_schema, config.SCHEMA_CACHE_TTL)
                    self._schema_cache = schema
                    self._schema_cache_time = datetime.now()
                except Exception as serialization_error:
                    logger.error(f"Schema序列化失败: {serialization_error}")
                    # 即使序列化失败也返回schema，但不缓存
                    self._schema_cache = schema
                    self._schema_cache_time = datetime.now()
                
                return schema
        except Exception as e:
            logger.error(f"获取Schema失败: {e}")
            raise

    def extract_entities_cached(self, question: str) -> Dict:
        """缓存的实体提取"""
        cache_key = generate_cache_key("entities", question)
        cached_entities = cache_manager.get(cache_key)
        if cached_entities:
            logger.info("正在从缓存中获取实体提取结果")
            return json.loads(cached_entities)
        
        try:
            prompt = f"""你是一位专业的命名实体识别专家。请从先理解问题的主要意图，并提取所有相关的实体。
            
            问题: {question}

            要包含的实体类型:
            1. 人物姓名（例如：任质斌、李先念、陈少敏等）
            2. 事件名称（例如：某某战役、某某战争、某某战斗、某某会议、某某运动等）
            3. 地点名称（例如：大悟山、浅水、中原、鄂豫、湖北等）
            4. 组织机构（例如：新四军第五师、中原军区等）
            5. 时间时期（例如：1941年、1941年1月、1941-01-01、早期革命、土地革命、抗日战争、解放战争等）
            6. 职务职位（例如：师长、政委、指挥员等）

            要求:
            - 只提取与问题直接相关的实体。
            - 以JSON格式返回，包含上述6个类别。
            - 每个类别都应是字符串列表。
            - 如果某个类别没有实体，返回一个空列表。
            - 只提取文本中提及的实体，避免引入未提及的内容。

            请以JSON格式返回结果:"""

            response = self.call_llm([
                {"role": "system", "content": "你是一位专业的命名实体识别专家，专注于革命历史领域。"},
                {"role": "user", "content": prompt}
            ])
            
            result_text = response.choices[0].message.content.strip()
            
            json_match = re.search(r'\{.*\}', result_text, re.DOTALL)
            if json_match:
                entities = json.loads(json_match.group())
            else:
                entities = json.loads(result_text)
            
            standardized_entities = {
                "persons": entities.get("人物姓名", entities.get("persons", [])),
                "events": entities.get("事件名称", entities.get("events", [])),
                "locations": entities.get("地点名称", entities.get("locations", [])),
                "organizations": entities.get("组织机构", entities.get("organizations", [])),
                "time_periods": entities.get("时间时期", entities.get("time_periods", [])),
                "positions": entities.get("职务职位", entities.get("positions", []))
            }
            
            cache_manager.set(cache_key, json.dumps(standardized_entities, ensure_ascii=False), config.ENTITY_CACHE_TTL)
            
            return standardized_entities
            
        except Exception as e:
            logger.error(f"实体提取失败: {e}")
            raise

    def generate_cypher_queries(self, question: str, schema: dict) -> List[Dict]:
        # def generate_cypher_queries(self, question: str, entities: dict, schema: dict) -> List[Dict]:
        """生成优化的Cypher查询"""
        # cache_key = generate_cache_key("cypher_gen", question, entities)
        cache_key = generate_cache_key("cypher_gen", question)
        cached_queries = cache_manager.get(cache_key)
        if cached_queries:
            logger.info("正在从缓存中获取Cypher查询")
            return json.loads(cached_queries)
        
        try:
            # Ensure 'name' is properly defined before using it in the Cypher query
            if 'name' not in locals():
                name = "默认值"  # Replace "默认值" with an appropriate default value or handle it dynamically

            # entities_str = json.dumps(entities, ensure_ascii=False, indent=2)
                        # - **提取的实体**: {entities_str}
            schema_str = json.dumps(schema, ensure_ascii=False, indent=2)

            prompt = f'''
            # 角色
            你是一位卓越的Neo4j Cypher查询生成专家，专注于将自然语言问题精准转换为高效的图数据库查询。你的核心使命是：基于用户的问题意图，严格按照知识图谱Schema结构，生成返回可视化图结构的最优Cypher查询。
            请特别注意：
            无论问题的具体内容或查询目的为何，你生成的Cypher查询必须返回图格式结果！必须使用 RETURN n, r, m 或等效的图结构返回语句！
            确保查询可直接执行，语法正确且性能优化！
            你将以专业、准确的方式完成自然语言到Cypher查询的"翻译"工作，始终确保结果的可视化呈现能力。
            ---

            ## 1. 知识图谱schema
            - {schema_str}

            ## 2. 用户输入
            - **用户问题**: {question}

            ## 3. 生成Cypher查询的核心要求
            1.  **目标**: 严格根据知识图谱模式层schema信息，生成1个与用户问题意图最匹配的Cypher查询。
            2.  **实体类别**:
                - 人物：根据属性person_category来划分，目前主要有三类："新四军第五师前辈"、"百岁诞辰前辈"、"九公山纪念馆"，person_category有两类数据格式一个是String 一个是List of String，一个人可以同时包含多个标签。当人物没有任何标签的时候，即这个人不属于新四军五师的时候，person_category属性为NULL。
                - 事件：根据属性category来划分，目前主要有三类："战役战斗"、"参加的战役战斗"、"教育和工作经历"。
                - 事件仅仅划分了上述三个类别，没有更多的信息。
            3.  **关系查询**:
                - 默认使用无方向查询 `(n)-[r]-(m)` 来探索两个节点间的所有关系，除非问题明确指定了方向，但是要注意查询的关系的去重，即两条相同的边不能同时被查询出。
                - 亲友关系即FAMILY_WITH中对关系的描述relationship_type仅包含："父辈","子辈","孙辈","祖辈","同辈"
                - 查询间接关系，优先查询一跳`(n)-[r]-(x)`，并且补充两跳 `(n)-[*1..2]-(x)`
            4.  **时间处理逻辑 **:
                - 时间有三类表示方式，主要存在于边的属性中：`time_value`（精确时间点）、`time_period`（历史时期）、`time_start` 和 `time_end`（时间范围）。
                - **精确时间点**: 如果问题涉及具体年份或日期（如“1949年发生了什么”），优先使用 `time_value` 属性进行精确匹配。`WHERE r.time_value = '1949'`。
                - **历史时期**: 如果问题涉及一个时期（如“抗日战争时期”），使用 `time_period` 属性进行模糊匹配。`WHERE r.time_period CONTAINS '抗日'`。
                - **时间范围**: 如果问题涉及一个时间段（如“1937年到1945年之间”），结合使用 `time_start` 和 `time_end` 属性。`WHERE r.time_start >= '1937' AND r.time_end <= '1945'`。
            5.  **返回格式**:
                - 所有问题的查询必须返回可视化的图格式，即 `RETURN n, r, m`或者`RETURN n`。
                - 必须包含`RETURN`子句。
                - 查询语句只返回不重复的关系和节点。。
            6.  **性能**: 请注意查询结果的去重；避免重复路径返回。并且在查询末尾添加 LIMIT 500 以限制返回结果数量，避免过载。
            

            ## 4. 示例
            ### 示例 1:
            用户问题: "查询任质斌的战友"
            预期Cypher查询: MATCH (p:Person {{name:"任质斌"}})-[r:COMRADE|COMRADE_WITH|INFERRED_COMRADE_WITH]-(c:Person) RETURN p, r, c LIMIT 300
            
            ### 示例 2:
            用户问题: "解放战争时期，任质斌参与了哪些战斗？"
            预期Cypher查询:  MATCH (p:Person {{name:"任质斌"}})-[r:PARTICIPATED_IN|INFERRED_PARTICIPATED_IN]->(e:Event) WHERE r.time_period CONTAINS '解放战争' AND e.category CONTAINS '战役战斗' RETURN p, r, e LIMIT 300
           
            ### 示例 3: 
            用户问题: "目前中总共多少位属于新四军五师？"
            预期Cypher查询: MATCH (n:Person) WHERE "新四军第五师前辈" IN n.person_category OR n.person_category CONTAINS "新四军第五师前辈" RETURN n

            ### 示例 4: 
            用户问题: "参与侏儒山战役的人有哪些？"
            预期Cypher查询:  MATCH (p:Person)-[r:PARTICIPATED_IN|INFERRED_PARTICIPATED_IN]->(e:Event) WHERE e.name = '侏儒山战役' RETURN p, r, e LIMIT 500
            
            ### 示例 5: 
            用户问题: "任质斌前辈参加了哪些重要战役战斗？"
            预期Cypher查询:  MATCH (p:Person)-[r:PARTICIPATED_IN|INFERRED_PARTICIPATED_IN]->(e:Event) WHERE e.category CONTAINS '战役战斗' RETURN p, r, e LIMIT 500
                     
            ### 示例 6: 
            用户问题: "刘少卿在抗日和解放战争时期按时间排序参与的组织机构和担任职务？？"
            预期Cypher查询:  MATCH (p:Person)-[r:PARTICIPATED_IN|INFERRED_PARTICIPATED_IN]->(e:Event) WHERE n.name='刘少卿' (r.time_period CONTAINS '抗日' OR r.time_period CONTAINS '解放战争') RETURN p, r, e ORDER BY r.time_value LIMIT 500
            
            ### 示例 7: 
            用户问题: "哪些家庭收录了三代？哪些家庭收录了两代？主要是哪些关系？？？"
            预期Cypher查询:  MATCH (n1)-[r:FAMILY_WITH]->(n2) RETURN r,n1,n2
            
                 
            ## 5. 输出格式要求
            请特别注意：
            无论问题的具体内容或查询目的为何，你生成的Cypher查询必须返回图格式结果！必须使用 RETURN n, r, m 或等效的图结构返回语句！
            请严格按照以下JSON格式返回，不要添加任何额外的解释或说明文字。
            {{
            "queries": [
                {{"purpose": "", "cypher": "MATCH ..."}}
            ]
            }}
            '''
            
            
            response = self.call_llm([
                {"role": "system", "content": "你是一位专业的Neo4j Cypher查询专家，专注于根据问题生成查询语句。"},
                {"role": "user", "content": prompt}
            ])
            
            result_text = response.choices[0].message.content.strip()
            
            json_match = re.search(r'\{.*\}', result_text, re.DOTALL)
            if json_match:
                queries_data = json.loads(json_match.group())
                
                if 'queries' in queries_data:
                    validated_queries = []
                    for query_info in queries_data['queries']:
                        cypher = query_info.get('cypher', '').strip()
                        
                        if cypher:
                            cypher = self.validate_and_fix_cypher(cypher)
                            if cypher:
                                validated_queries.append({
                                    'purpose': query_info.get('purpose', '未知目的'),
                                    'cypher': cypher
                                })
                    
                    queries_data['queries'] = validated_queries
                
                cache_manager.set(cache_key, json.dumps(queries_data, ensure_ascii=False), config.QUERY_CACHE_TTL)
                
                return queries_data['queries']
            else:
                raise ValueError("无法解析查询生成结果")
                
        except Exception as e:
            logger.error(f"Cypher查询生成失败: {e}")
            raise

    def validate_and_fix_cypher(self, cypher: str) -> str:
        """验证并修复Cypher查询"""
        try:
            cypher = re.sub(r'\s+', ' ', cypher).strip()
            
            if re.search(r'\bRETURN\s*$', cypher, re.IGNORECASE):
                if 'path' in cypher.lower():
                    cypher += ' path LIMIT 500'
                elif re.search(r'\b(p|person)\b.*\b(e|event)\b', cypher, re.IGNORECASE):
                    cypher += ' p, r, e LIMIT 500'
                elif re.search(r'\b(p|person)\b', cypher, re.IGNORECASE):
                    cypher += ' p LIMIT 500'
                else:
                    cypher += ' * LIMIT 500'
            
            elif not re.search(r'\bRETURN\b', cypher, re.IGNORECASE):
                if 'path' in cypher.lower():
                    cypher += ' RETURN path LIMIT 500'
                else:
                    cypher += ' RETURN * LIMIT 500'
            
            if not re.search(r'\bLIMIT\b', cypher, re.IGNORECASE):
                cypher += ' LIMIT 500'
            
            return cypher
            
        except Exception as e:
            logger.warning(f"Cypher修复失败: {e}")
            return ""

    def execute_cypher_query(self, cypher_query: str, max_retries: int = 3) -> Dict:
        """执行一个Cypher查询,带有重试机制"""
        global driver
        import time
        
        for attempt in range(max_retries):
            try:
                logger.info(f"正在执行Cypher查询 (尝试 {attempt + 1}/{max_retries}): {cypher_query}")
                
                # 使用超时设置创建会话
                with driver.session(default_access_mode='READ') as session:
                    # 设置事务超时
                    result = session.run(cypher_query)
                    keys = result.keys()
                    records_list = list(result)
                    
                    is_graph = any(isinstance(value, (Node, Relationship, Path)) 
                                   for record in records_list for value in record.values())
                    
                    if is_graph:
                        data = process_graph_result(records_list)
                        result_type = "graph"
                    else:
                        data = process_table_result(keys, records_list)
                        result_type = "table"
                    
                    logger.info(f"Cypher查询执行成功，返回 {len(records_list)} 条记录")
                    return {"success": True, "type": result_type, "data": data}
                    
            except Exception as e:
                error_msg = str(e)
                logger.warning(f"Cypher执行尝试 {attempt + 1} 失败: {error_msg}")
                
                # 如果是连接错误，尝试重新初始化驱动
                if "ConnectionResetError" in error_msg or "Unable to retrieve routing" in error_msg:
                    if attempt < max_retries - 1:
                        logger.info("检测到连接问题，等待后重试...")
                        time.sleep(2 ** attempt)  # 指数退避: 1秒, 2秒, 4秒
                        
                        # 尝试重新初始化连接
                        try:
                            from neo4j_driver import initialize_neo4j_driver
                            driver = initialize_neo4j_driver()
                            logger.info("Neo4j驱动已重新初始化")
                        except Exception as reinit_error:
                            logger.error(f"重新初始化驱动失败: {reinit_error}")
                        
                        continue
                    else:
                        logger.error(f"Cypher执行在 {max_retries} 次尝试后仍然失败: {error_msg}")
                        return {
                            "success": False, 
                            "error": f"数据库连接错误，请稍后重试。详情: {error_msg}"
                        }
                else:
                    # 非连接错误，直接返回
                    logger.error(f"Cypher执行失败: {error_msg}")
                    return {"success": False, "error": error_msg}
        
        return {
            "success": False, 
            "error": f"查询在 {max_retries} 次尝试后失败"
        }

    def execute_single_query(self, queries: List[Dict]) -> List[Dict]:
        """执行单个查询，返回结果列表，适配原有的格式"""
        # 检查传入的是否为列表，如果不是，则将其转换为一个单元素列表
        if isinstance(queries, dict):
            queries = queries['queries']
            
        if not queries:
            return []
        
        query_info = queries[0]
        result = self.execute_cypher_query(query_info['cypher'])
        
        if result['success']:
            return [{
                "purpose": query_info['purpose'],
                "data": result,
                "query": query_info['cypher']
            }]
        else:
            return []



    def format_all_context_data(self, context_data: List[Dict]) -> str:
        """优化的上下文格式化 - 支持完整模式层"""
        if not context_data:
            return "未找到相关信息。"
            
        formatted_sections = []
        
        for item in context_data:
            purpose = item.get("purpose", "未知目的")
            data = item.get("data", {})
            
            formatted_sections.append(f"======{purpose}======")
            
            if data.get("type") == "table":
                rows = data.get("data", {}).get("rows", [])
                if rows:
                    for i, row in enumerate(rows):
                        row_text = ", ".join([f"{k}: {v}" for k, v in row.items() if v is not None])
                        formatted_sections.append(f"[{i+1}] - {row_text}")
            
            elif data.get("type") == "graph":
                nodes = data.get("data", {}).get("nodes", [])
                links = data.get("data", {}).get("links", [])
                
                # 分类节点
                person_nodes = [n for n in nodes if n.get("category") == "Person"]
                event_nodes = [n for n in nodes if n.get("category") == "Event"]
                
                # 格式化人物节点
                if person_nodes:
                    formatted_sections.append("【人物信息】")
                    for i, node in enumerate(person_nodes):
                        name = node.get("name", "未知")
                        props = node.get("properties", {})
                        info_parts = [f"姓名：{name}"]
                        
                        # 基础信息
                        if props.get("gender"): 
                            info_parts.append(f"性别：{props['gender']}")
                        if props.get("aliases"): 
                            # 别名可能是 '[]' 字符串或列表
                            aliases = props['aliases']
                            if isinstance(aliases, str) and aliases != '[]':
                                # 清理别名字符串中的方括号与引号，避免在格式化时出现语法问题
                                cleaned_aliases = aliases.strip('[]').replace("'", "")
                                info_parts.append("别名：" + cleaned_aliases)
                            elif isinstance(aliases, list) and aliases:
                                info_parts.append(f"别名：{', '.join(aliases)}")
                        if props.get("birth_date"): 
                            info_parts.append(f"出生日期：{props['birth_date']}")
                        if props.get("death_date"): 
                            info_parts.append(f"逝世日期：{props['death_date']}")
                        if props.get("birth_place"): 
                            info_parts.append(f"出生地：{props['birth_place']}")

                        # 革命经历
                        if props.get("join_revolution_date"): 
                            info_parts.append(f"参加革命时间：{props['join_revolution_date']}")
                        if props.get("join_party_date"): 
                            info_parts.append(f"入党时间：{props['join_party_date']}")
                        
                        # 分类标签
                        if props.get("person_category"):
                            category = props['person_category']
                            if isinstance(category, list):
                                info_parts.append(f"类别：{', '.join(category)}")
                            else:
                                info_parts.append(f"类别：{category}")
                        
                        # 家庭关系
                        if props.get("is_family_member"): 
                            info_parts.append(f"是否家属：是")
                        if props.get("generation"): 
                            info_parts.append(f"辈分：{props['generation']}")
                                            
                        formatted_sections.append(f"[{i+1}] - {', '.join(info_parts)}")
                
                # 格式化事件节点
                if event_nodes:
                    formatted_sections.append("【事件信息】")
                    for i, node in enumerate(event_nodes):
                        name = node.get("name", "未知")
                        props = node.get("properties", {})
                        category = props.get("category", "未知类型")
                        
                        formatted_sections.append(f"[{i+1}]- {name} ({category}) ")
                        
                        # 战役战斗相关信息
                        if props.get('battle_time'): 
                            formatted_sections.append(f"  战役时间：{props['battle_time']}")
                        if props.get('battle_area'): 
                            formatted_sections.append(f"  战役地区：{props['battle_area']}")
                        if props.get('our_forces'): 
                            formatted_sections.append(f"  我方兵力：{props['our_forces']}")
                        if props.get('enemy_forces'): 
                            formatted_sections.append(f"  敌方兵力：{props['enemy_forces']}")
                        if props.get('battle_process'): 
                            process = props['battle_process']
                            # 截断过长的战斗过程
                            if len(process) > 500:
                                process = process[:500] + "..."
                            formatted_sections.append(f"  战斗过程：{process}")
                        if props.get('battle_result'): 
                            formatted_sections.append(f"  战斗结果：{props['battle_result']}")
                
                # 格式化关系
                if links:
                    formatted_sections.append("【关系信息】")
                    for i, link in enumerate(links):
                        rel_name = link.get("name", "未知关系")
                        rel_props = link.get("properties", {})
                        source_node = next((n for n in nodes if n["id"] == link.get("source")), None)
                        target_node = next((n for n in nodes if n["id"] == link.get("target")), None)
                        
                        if source_node and target_node:
                            formatted_sections.append(
                                f"[{i+1}] {source_node['name']} --{rel_name}--> {target_node['name']}"
                            )
                            
                            # 时间信息
                            if rel_props.get('time_value'):
                                formatted_sections.append(f"  时间：{rel_props['time_value']}")
                            if rel_props.get('time_period'):
                                formatted_sections.append(f"  时期：{rel_props['time_period']}")
                            if rel_props.get('time_start'):
                                formatted_sections.append(f"  开始时间：{rel_props['time_start']}")
                            if rel_props.get('time_end'):
                                formatted_sections.append(f"  结束时间：{rel_props['time_end']}")
                            
                            # 地点信息
                            if rel_props.get('location'):
                                formatted_sections.append(f"  地点：{rel_props['location']}")
                            
                            # 组织/机构
                            if rel_props.get('institution'):
                                formatted_sections.append(f"  组织/机构：{rel_props['institution']}")
                            
                            # 职位
                            if rel_props.get('position'):
                                formatted_sections.append(f"  职位：{rel_props['position']}")
                            
                            # 关系详情
                            rel_type = rel_props.get('relationship_type') or rel_props.get('relationship') or rel_props.get('relationship_to_event')
                            if rel_type:
                                formatted_sections.append(f"  关系类型：{rel_type}")
                            if rel_props.get('relationship_description'):
                                formatted_sections.append(f"  关系描述：{rel_props['relationship_description']}")

                            # 事件关联
                            if rel_props.get('event_name'):
                                formatted_sections.append(f"  关联事件：{rel_props['event_name']}")
                            if rel_props.get('battle_event_name'):
                                formatted_sections.append(f"  关联战役：{rel_props['battle_event_name']}")

                            # 推理信息
                            if rel_props.get('inference_reasoning'):
                                formatted_sections.append(f"  推理依据：{rel_props['inference_reasoning']}")
                            if rel_props.get('inference_confidence'):
                                formatted_sections.append(f"  置信度：{rel_props['inference_confidence']}")
                            
                            # 原始文本
                            if rel_props.get('source_text'):
                                text = rel_props['source_text']
                                if len(text) > 100:
                                    text = text[:100] + "..."
                                formatted_sections.append(f'''  原始文本："{text}"''')
            
            formatted_sections.append("")
        
        # 格式化上下文结果
        return "\n".join(formatted_sections)

    def format_all_context_data_GroupChat(self, context_data: List[Dict]) -> str:
        """知识图谱格式化"""
        if not context_data:
            return "未找到相关信息。"
        
        formatted_sections = []
        
        for item in context_data:
            purpose = item.get("purpose", "未知目的")
            data = item.get("data", {})
            
            formatted_sections.append(f"## {purpose}\n")
            
            if data.get("type") == "table":
                rows = data.get("data", {}).get("rows", [])
                if rows:
                    for i, row in enumerate(rows, 1):
                        row_text = " | ".join([f"{k}:{v}" for k, v in row.items() if v])
                        formatted_sections.append(f"{i}. {row_text}")
            
            elif data.get("type") == "graph":
                nodes = data.get("data", {}).get("nodes", [])
                links = data.get("data", {}).get("links", [])
                
                # 识别核心人物
                core_person = self._identify_core_person(purpose, nodes)
                if not core_person:
                    continue
                
                # 1. 基本信息
                formatted_sections.append(self._format_person_profile(core_person))
                
                # 2. 生平经历(按时间排序的事件)
                career_events = self._format_career_events(core_person, nodes, links)
                if career_events:
                    formatted_sections.append("\n### 生平经历")
                    formatted_sections.extend(career_events)
                
                # 3. 参加的战役战斗
                battles = self._format_battles(core_person, nodes, links)
                if battles:
                    formatted_sections.append("\n### 参加的战役战斗")
                    formatted_sections.extend(battles)
                
                # 4. 社会关系
                relations = self._format_relationships(core_person, nodes, links)
                if relations:
                    formatted_sections.append("\n### 社会关系")
                    formatted_sections.extend(relations)
            
            formatted_sections.append("")
        
        return "\n".join(formatted_sections)


    def _identify_core_person(self, purpose: str, nodes: List[Dict]) -> Dict:
        """识别核心人物"""
        for node in nodes:
            if node.get("category") != "Person":
                continue
            props = node.get("properties", {})
            if props.get("is_family_member"):
                continue
            name = node.get("name", "")
            if name and name in purpose:
                return node
        
        for node in nodes:
            if node.get("category") != "Person":
                continue
            props = node.get("properties", {})
            if props.get("is_family_member"):
                continue
            if props.get("birth_date"):
                return node
        
        return nodes[0] if nodes else None


    def _format_person_profile(self, person: Dict) -> str:
        """格式化基本信息"""
        props = person.get("properties", {})
        name = person.get("name", "未知")
        
        info = [f"**{name}**"]
        
        # 基本信息行
        basic = []
        if props.get("gender"):
            basic.append(props["gender"])
        if props.get("birth_date"):
            basic.append(f"{props['birth_date']}生")
        if props.get("death_date"):
            basic.append(f"{props['death_date']}逝")
        if props.get("birth_place"):
            basic.append(f"籍贯:{props['birth_place']}")
        if basic:
            info.append(" | ".join(basic))
        
        # 革命经历行
        revolution = []
        if props.get("join_revolution_date"):
            revolution.append(f"{props['join_revolution_date']}参加革命")
        if props.get("join_party_date"):
            revolution.append(f"{props['join_party_date']}入党")
        if revolution:
            info.append(" | ".join(revolution))
        
        # 别名
        if props.get("aliases"):
            aliases = props["aliases"]
            if isinstance(aliases, list) and aliases:
                info.append(f"别名: {', '.join(aliases)}")
            elif isinstance(aliases, str) and aliases not in ['[]', '']:
                cleaned = aliases.strip('[]').replace("'", "").replace('"', '')
                if cleaned:
                    info.append(f"别名: {cleaned}")
        
        # 类别
        if props.get("person_category"):
            category = props["person_category"]
            if isinstance(category, list):
                info.append(f"类别: {', '.join(category)}")
            elif category:
                info.append(f"类别: {category}")
        
        return "\n".join(info)


    def _format_career_events(self, core_person: Dict, nodes: List[Dict], 
                            links: List[Dict]) -> List[str]:
        """格式化生平经历事件 - 按时间段分组展示"""
        core_id = core_person.get("id")
        node_map = {n["id"]: n for n in nodes}
        
        events = []
        
        for link in links:
            if link.get("source") != core_id or link.get("name") not in ["PARTICIPATED_IN", "INFERRED_PARTICIPATED_IN"]:
                continue
            
            target = node_map.get(link.get("target"))
            if not target or target.get("category") != "Event":
                continue
            
            # 过滤战斗事件
            event_props = target.get("properties", {})
            if event_props.get("category") == "参加的战役战斗" or event_props.get("category") == "战役战斗" :
                continue
            
            event_info = self._parse_event(target, link)
            if event_info:
                # 查找该事件中的同事（通过共同参与的事件关联）
                event_info["colleagues"] = self._find_event_colleagues(
                    core_id, target.get("id"), nodes, links
                )
                events.append(event_info)
        
        # 按时间排序
        events.sort(key=lambda x: x["sort_key"])
        
        # 按时间段分组
        grouped_events = self._group_events_by_time_period(events)
        
        # 格式化输出
        output = []
        for time_period, period_events in grouped_events:
            # 时间段标题
            output.append(f"\n**{time_period}**")
            
            for event in period_events:
                desc_parts = [event["name"]]
                
                # 添加具体时间（如果不是时期描述）
                if event.get("specific_time") and event["specific_time"] != time_period:
                    desc_parts.append(f"({event['specific_time']})")
                
                    # **中华人民共和国成立后**（职位与name重复）
                    #   • 担任书记 - 任书记 - 在第三届全国政协机关党组
                    #   • 担任部长 - 任部长 - 在中南局统战部
                # 添加职位
                # if event.get("position"):
                #     desc_parts.append(f"任{event['position']}")
                
                # 添加机构
                if event.get("institution"):
                    desc_parts.append(f"在{event['institution']}")
                
                # 添加地点
                if event.get("location"):
                    desc_parts.append(f"于{event['location']}")
                
                # 添加关联人物(同事关系)
                if event.get("colleagues"):
                    colleagues = event["colleagues"]
                    if len(colleagues) <= 3:
                        desc_parts.append(f"(同事: {', '.join(colleagues)})")
                    else:
                        desc_parts.append(f"(同事: {', '.join(colleagues[:3])} 等{len(colleagues)}人)")
                
                output.append(f"  • {' - '.join(desc_parts)}")
        
        return output


    def _parse_event(self, event_node: Dict, link: Dict) -> Dict:
        """解析单个事件"""
        props = event_node.get("properties", {})
        link_props = link.get("properties", {})
        
        event_name = event_node.get("name", "")
        
        # 提取时间
        time_value = link_props.get("time_value") or props.get("time_value")
        time_period = link_props.get("time_period") or props.get("time_period")
        time_start = link_props.get("time_start")
        time_end = link_props.get("time_end")
        
        # 确定主要时间显示
        time_str = time_value or time_start or time_period or ""
        if not time_str:
            return None
        
        # 时间范围处理
        if time_end and time_end != time_str:
            time_str = f"{time_str}-{time_end}"
        
        return {
            "time": time_str,
            "time_period": time_period or "",  # 时间段（如"抗日战争时期"）
            "specific_time": time_value or time_start or "",  # 具体时间
            "sort_key": self._parse_time_for_sort(time_str),
            "name": event_name,
            "position": link_props.get("position"),
            "institution": link_props.get("institution"),
            "location": link_props.get("location"),
            "colleagues": None  # 将在后续填充
        }
    
    def _group_events_by_time_period(self, events: List[Dict]) -> List[Tuple[str, List[Dict]]]:
        """按时间段分组事件"""
        from collections import OrderedDict
        
        grouped = OrderedDict()
        
        for event in events:
            # 优先使用时间段，否则使用具体时间
            period = event.get("time_period") or event.get("specific_time") or event.get("time")
            
            if period not in grouped:
                grouped[period] = []
            
            grouped[period].append(event)
        
        return list(grouped.items())
    
    def _find_event_colleagues(self, core_person_id: str, event_id: str, 
                               nodes: List[Dict], links: List[Dict]) -> List[str]:
        """查找在同一事件中的同事（通过两跳关系）"""
        node_map = {n["id"]: n for n in nodes}
        colleagues = set()
        
        # 查找所有参与同一事件的人物
        for link in links:
            if link.get("target") != event_id:
                continue
            
            if link.get("name") not in ["PARTICIPATED_IN", "INFERRED_PARTICIPATED_IN"]:
                continue
            
            person_id = link.get("source")
            if person_id == core_person_id:
                continue
            
            person_node = node_map.get(person_id)
            if person_node and person_node.get("category") == "Person":
                person_name = person_node.get("name")
                if person_name:
                    colleagues.add(person_name)
        
        return sorted(list(colleagues))


    def _format_battles(self, core_person: Dict, nodes: List[Dict], 
                        links: List[Dict]) -> List[str]:
        """格式化战役战斗"""
        core_id = core_person.get("id")
        node_map = {n["id"]: n for n in nodes}
        
        battles = []
        
        for link in links:
            # 检查关系类型，包含直接和推断的参与关系
            if link.get("source") != core_id or link.get("name") not in ["PARTICIPATED_IN", "INFERRED_PARTICIPATED_IN"]:
                continue
            
            target = node_map.get(link.get("target"))
            if not target or target.get("category") != "Event":
                continue
            
            event_props = target.get("properties", {})
            event_category = event_props.get("category", "")
            
            # 只包含战役战斗类别的事件
            if event_category not in ["参加的战役战斗", "战役战斗"]:
                continue
            
            link_props = link.get("properties", {})
            battle_name = target.get("name", "")
            time_str = link_props.get("time_value") or event_props.get("battle_time") or ""
            location = link_props.get("location") or event_props.get("battle_area") or ""
            
            # 提取战役详细信息
            battle_info = {
                "name": battle_name,
                "time": time_str,
                "location": location,
                "our_forces": event_props.get("our_forces", ""),
                "enemy_forces": event_props.get("enemy_forces", ""),
                "battle_process": event_props.get("battle_process", ""),
                "battle_result": event_props.get("battle_result", ""),
                "sort_key": self._parse_time_for_sort(time_str)
            }
            battles.append(battle_info)
        
        # 按时间排序
        battles.sort(key=lambda x: x["sort_key"])
        
        output = []
        for battle in battles:
            # 战役名称和基本信息
            parts = [battle["name"]]
            if battle["time"]:
                parts.append(battle["time"])
            if battle["location"]:
                parts.append(battle["location"])
            
            output.append(f"**{' - '.join(parts)}**")
            
            # 详细信息（如果存在）
            details = []
            if battle.get("our_forces"):
                details.append(f"  - 我方兵力: {battle['our_forces']}")
            if battle.get("enemy_forces"):
                details.append(f"  - 敌方兵力: {battle['enemy_forces']}")
            if battle.get("battle_process"):
                # 战斗过程可能较长，截取前500字符以防爆表
                proc = battle["battle_process"]
                if isinstance(proc, str) and len(proc) > 500:
                    proc = proc[:500] + "..."
                details.append(f"  - 战斗过程: {proc}")
            if battle.get("battle_result"):
                details.append(f"  - 战斗结果: {battle['battle_result']}")
            
            if details:
                output.extend(details)
            
            output.append("")  # 空行分隔
        
        return output


    def _format_relationships(self, core_person: Dict, nodes: List[Dict], 
                            links: List[Dict]) -> List[str]:
        """格式化社会关系 - 包含直接和间接关系，以及关系描述"""
        core_id = core_person.get("id")
        core_name = core_person.get("name", "")
        node_map = {n["id"]: n for n in nodes}
        
        # 关系分类（区分直接和间接）
        relations = {
            "战友": {"direct": [], "indirect": []},
            "同事": {"direct": [], "indirect": []},
            "上下级": {"direct": [], "indirect": []},
            "家庭": {"direct": [], "indirect": []},
            "其他": {"direct": [], "indirect": []}  # 新增：其他直接关系
        }
        
        # 第一步：收集所有直接关系
        direct_persons = set()
        processed_pairs = set()
        
        for link in links:
            source_id = link.get("source")
            target_id = link.get("target")
            
            if core_id not in [source_id, target_id]:
                continue
            
            other_id = target_id if source_id == core_id else source_id
            pair = tuple(sorted([core_id, other_id]))
            if pair in processed_pairs:
                continue
            processed_pairs.add(pair)
            
            other = node_map.get(other_id)
            if not other or other.get("category") != "Person":
                continue
            
            direct_persons.add(other_id)
            other_name = other.get("name", "")
            rel_props = link.get("properties", {})
            rel_type = rel_props.get("relationship_type", "")
            rel_desc = rel_props.get("relationship_description", "")
            rel_name = link.get("name", "")
            
            # 构建完整的人物描述（包含relationship_description）
            person_desc = other_name
            desc_parts = []
            
            # 判断是否为推断关系（INFERRED_开头的关系类型）
            is_inferred = rel_name.startswith("INFERRED_")
            
            # 添加关系类型
            if rel_type:
                desc_parts.append(rel_type)
            
            # 添加关系描述（战友、同事关系中的推断关系不添加描述）
            if rel_desc:
                # 如果是战友或同事关系，且是推断关系，则不添加描述
                if rel_name in ["COMRADE", "INFERRED_COMRADE", "INFERRED_COMRADE_WITH"]:
                    if not is_inferred:
                        desc_parts.append(rel_desc)
                else:
                    # 其他关系类型正常添加描述
                    desc_parts.append(rel_desc)
            
            # 如果有描述信息，添加到人物名后
            if desc_parts:
                person_desc = f"{other_name}({'; '.join(desc_parts)})"
            
            # 分类直接关系
            if "FAMILY" in rel_name:
                relations["家庭"]["direct"].append(person_desc)
            elif rel_name in ["COMRADE", "INFERRED_COMRADE"]:
                relations["战友"]["direct"].append(person_desc)
            elif rel_type in ["上级", "下级"]:
                relations["上下级"]["direct"].append(person_desc)
            elif "COMRADE_WITH" in rel_name or "PARTICIPATED_IN" in rel_name:
                # 同事关系，提取共同参与的事件
                event = rel_props.get("event_name", "")
                # if event:
                    # if desc_parts:
                    #     person_desc = f"{other_name}({'; '.join(desc_parts)}; 共同参与: {event})"
                    # else:
                    #     person_desc = f"{other_name}(共同参与: {event})"
                relations["同事"]["direct"].append(person_desc)
            else:
                # 其他类型的直接关系
                relations["其他"]["direct"].append(person_desc)
        
        # 第二步：通过中间节点发现间接关系
        indirect_relations = self._find_indirect_relationships(
            core_id, core_name, direct_persons, nodes, links, node_map
        )
        
        # 合并间接关系
        for rel_type, persons in indirect_relations.items():
            if rel_type in relations:
                relations[rel_type]["indirect"] = persons
        
        # 格式化输出
        output = []
        
        # 战友关系 - 完整显示，不省略
        if relations["战友"]["direct"]:
            direct_comrades = relations["战友"]["direct"]
            output.append(f"**战友**: {', '.join(direct_comrades)}")
        
        # 战友的战友 - 按中间人分组显示
        if indirect_relations.get("战友"):
            indirect_comrades_by_person = indirect_relations["战友"]
            if indirect_comrades_by_person:
                output.append(f"**战友的战友**:")
                for intermediate, persons in indirect_comrades_by_person.items():
                    output.append(f"  • 通过{intermediate}: {', '.join(persons)}")
        
        # 同事关系 - 完整显示
        if relations["同事"]["direct"]:
            direct_colleagues = relations["同事"]["direct"]
            output.append(f"**同事关系**: {'; '.join(direct_colleagues)}")
        
        # 间接同事 - 按中间人分组显示
        if indirect_relations.get("同事"):
            indirect_colleagues_by_person = indirect_relations["同事"]
            if indirect_colleagues_by_person:
                output.append(f"**间接同事**:")
                for intermediate, persons in indirect_colleagues_by_person.items():
                    output.append(f"  • 通过{intermediate}: {', '.join(persons)}")
        
        # 上下级关系
        if relations["上下级"]["direct"]:
            output.append(f"**上下级关系**: {', '.join(relations['上下级']['direct'])}")
        
        # 家庭关系
        if relations["家庭"]["direct"]:
            output.append(f"**家庭关系**: {', '.join(relations['家庭']['direct'])}")
        
        # 其他直接关系
        if relations["其他"]["direct"]:
            output.append(f"**其他关系**: {', '.join(relations['其他']['direct'])}")
        
        # 间接认识的人 - 按中间人分组显示
        if indirect_relations.get("间接认识"):
            indirect_persons_by_person = indirect_relations["间接认识"]
            if indirect_persons_by_person:
                output.append(f"**间接认识的人**:")
                for intermediate, persons in indirect_persons_by_person.items():
                    output.append(f"  • 通过{intermediate}: {', '.join(persons)}")
        
        return output
    
    def _find_indirect_relationships(self, core_id: str, core_name: str, 
                                    direct_persons: set, nodes: List[Dict], 
                                    links: List[Dict], node_map: Dict) -> Dict:
        """查找间接关系（两跳）- 按中间人分组"""
        # 按中间人分组的间接关系
        indirect_by_intermediate = {
            "战友": {},  # {中间人: [人物列表]}
            "同事": {},
            "间接认识": {}
        }
        
        processed = set()
        categorized = set()  # 记录已分类的人物
        
        # 遍历所有关系，寻找 core_person -> intermediate -> target 的路径
        for link1 in links:
            # 找到核心人物的直接关联
            if link1.get("source") != core_id and link1.get("target") != core_id:
                continue
            
            intermediate_id = (link1.get("target") if link1.get("source") == core_id 
                             else link1.get("source"))
            
            if intermediate_id == core_id or intermediate_id not in direct_persons:
                continue
            
            intermediate = node_map.get(intermediate_id)
            if not intermediate:
                continue
            
            intermediate_name = intermediate.get("name", "")
            
            # 查找中间人物的关联
            for link2 in links:
                if link2.get("source") != intermediate_id and link2.get("target") != intermediate_id:
                    continue
                
                target_id = (link2.get("target") if link2.get("source") == intermediate_id 
                           else link2.get("source"))
                
                # 排除核心人物和直接关系人物
                if target_id == core_id or target_id in direct_persons or target_id == intermediate_id:
                    continue
                
                if target_id in processed:
                    continue
                
                target = node_map.get(target_id)
                if not target or target.get("category") != "Person":
                    continue
                
                processed.add(target_id)
                target_name = target.get("name", "")
                rel_name = link2.get("name", "")
                rel_props = link2.get("properties", {})
                rel_desc = rel_props.get("relationship_description", "")
                
                # 判断是否为推断关系
                is_inferred = rel_name.startswith("INFERRED_")
                
                # 构建人物描述（战友、同事的推断关系不添加描述）
                person_desc = target_name
                # 战友和同事关系：只有非推断关系才显示描述
                if rel_name in ["COMRADE", "INFERRED_COMRADE", "COMRADE_WITH", "INFERRED_COMRADE_WITH"]:
                    if rel_desc and not is_inferred:
                        person_desc = f"{target_name}({rel_desc})"
                else:
                    # 其他关系类型正常显示描述
                    if rel_desc:
                        person_desc = f"{target_name}({rel_desc})"
                
                # 分类间接关系并按中间人分组
                if rel_name in ["COMRADE", "INFERRED_COMRADE"]:
                    if intermediate_name not in indirect_by_intermediate["战友"]:
                        indirect_by_intermediate["战友"][intermediate_name] = []
                    indirect_by_intermediate["战友"][intermediate_name].append(person_desc)
                    categorized.add(target_id)
                elif "COMRADE_WITH" in rel_name or "PARTICIPATED_IN" in rel_name:
                    if intermediate_name not in indirect_by_intermediate["同事"]:
                        indirect_by_intermediate["同事"][intermediate_name] = []
                    indirect_by_intermediate["同事"][intermediate_name].append(person_desc)
                    categorized.add(target_id)
        
        # 第二次遍历：收集所有其他间接认识的人
        for link1 in links:
            if link1.get("source") != core_id and link1.get("target") != core_id:
                continue
            
            intermediate_id = (link1.get("target") if link1.get("source") == core_id 
                             else link1.get("source"))
            
            if intermediate_id == core_id or intermediate_id not in direct_persons:
                continue
            
            intermediate = node_map.get(intermediate_id)
            if not intermediate:
                continue
            
            intermediate_name = intermediate.get("name", "")
            
            # 查找中间人物的所有关联
            for link2 in links:
                if link2.get("source") != intermediate_id and link2.get("target") != intermediate_id:
                    continue
                
                target_id = (link2.get("target") if link2.get("source") == intermediate_id 
                           else link2.get("source"))
                
                # 排除已处理的人物
                if (target_id == core_id or target_id in direct_persons or 
                    target_id == intermediate_id or target_id in categorized):
                    continue
                
                target = node_map.get(target_id)
                if not target or target.get("category") != "Person":
                    continue
                
                categorized.add(target_id)
                target_name = target.get("name", "")
                rel_props = link2.get("properties", {})
                rel_desc = rel_props.get("relationship_description", "")
                
                # 构建描述
                person_desc = target_name
                if rel_desc:
                    person_desc = f"{target_name}({rel_desc})"
                
                # 按中间人分组
                if intermediate_name not in indirect_by_intermediate["间接认识"]:
                    indirect_by_intermediate["间接认识"][intermediate_name] = []
                indirect_by_intermediate["间接认识"][intermediate_name].append(person_desc)
        
        return indirect_by_intermediate


    def _parse_time_for_sort(self, time_str: str) -> int:
        """解析时间用于排序"""
        import re
        
        # 提取年份
        year_match = re.search(r'(\d{4})', time_str)
        if not year_match:
            return 0
        
        year = int(year_match.group(1))
        
        # 提取月份
        month_match = re.search(r'(\d{1,2})月', time_str)
        if month_match:
            month = int(month_match.group(1))
            return year * 100 + month
        
        return year * 100

    def unified_nl2cypher_and_rag(self, question: str, mode: str = "rag") -> Generator[Dict, None, None]:
        """统一的NL2Cypher和RAG处理流程"""
        logger.info(f"开始统一处理: {question}, 模式: {mode}")
        
        try:
            if mode == "rag":
                yield {"type": "step", "step": "处理", "message": "正在提取实体和获取Schema..."}
            
            schema_future = executor.submit(self.get_schema_cached)
            # entities_future = executor.submit(self.extract_entities_cached, question)
            
            schema = schema_future.result()
            # entities = entities_future.result()
            
            # if mode == "rag":
                # yield {"type": "entities", "data": entities}
            
            if mode == "rag":
                yield {"type": "step", "step": "生成查询策略", "message": "正在生成优化的检索查询..."}
            
            # queries = self.generate_cypher_queries(question, entities, schema)
            queries = self.generate_cypher_queries(question, schema)
            
            if isinstance(queries, dict) and 'queries' in queries:
                queries_list = queries['queries']
            else:
                queries_list = queries
            
            if mode == "rag":
                yield {"type": "retrieval_plan", "data": {"queries": queries}}
            
            if mode == "rag":
                yield {"type": "step", "step": "执行查询", "message": "正在执行检索查询..."}
            
            # 使用新的单次查询执行方法
            all_context_data = self.execute_single_query(queries)
            
            # if mode == "nl2cypher":
            #     if queries and all_context_data:
            #         first_query = queries[0]
            #         first_result = all_context_data[0] if all_context_data else None
            #         if first_result and first_result.get('data', {}).get('success'):
            #             return {
            #                 "success": True,
            #                 "question": question,
            #                 "cypher": first_query['cypher'],
            #                 "result": first_result['data'],
            #                 "attempts": 1
            #             }
            #     return {"success": False, "error": "无法生成有效的Cypher查询"}
            if mode == "nl2cypher":
                if queries_list and all_context_data:
                    first_query = queries_list[0]
                    first_result = all_context_data[0] if all_context_data else None
                    if first_result and first_result.get('data', {}).get('success'):
                        # 将 return 语句改为 yield，并添加 'complete' 类型以标识结束
                        yield {
                            "type": "complete",
                            "success": True,
                            "question": question,
                            "cypher": first_query['cypher'],
                            "result": first_result['data'],
                            "attempts": 1
                        }
                        return # 结束生成器
                
                # 将失败的 return 语句也改为 yield
                yield {"type": "error", "success": False, "error": "无法生成有效的Cypher查询"}
                return # 结束生成器
            
            if all_context_data:
                yield {
                    "type": "retrieval_result", 
                    "purpose": all_context_data[0]['purpose'], 
                    "success": True, 
                    "data": all_context_data[0]['data']
                }
            
            yield {"type": "step", "step": "组织上下文", "message": "正在组织所有检索到的信息..."}
            
            formatted_context = self.format_all_context_data(all_context_data)
            yield {"type": "context", "data": formatted_context}
            
            yield {"type": "step", "step": "生成专业回答", "message": "正在基于检索到的信息生成专业的历史回答..."}
            
            final_prompt = f"""你是一名数据分析助手，尤其是擅长新四军五师的历史研究。你的任务是严格根据下方的[查询到的数据]来回答[用户问题]。

            [查询到的数据]
            {formatted_context}

            [用户问题]
            {question}

            [回答规则]
            1. **完全基于数据**: 你的答案必须完全来自[查询到的数据]。不要使用你自己的任何背景知识或数据以外的信息。
            2. **直接引用**: 在可能的情况下，直接从数据中提取信息来构建答案。
            3. **信息未找到**: 如果[查询到的数据]中没有足够的信息来回答[用户问题]，你必须明确声明：“根据查询到的信息，无法回答此问题。”
            4. **简洁明了**: 使用清晰、直接的语言来回答问题。
            5. **良好格式**: 适当地使用Markdown格式来突出重点。

            [重要指导]
            1. **历史准确性**: 严格遵循提供的数据，确保所有事实、时间、地点和关系的准确性。
            2. **内容深度**: 不要只回答表面问题；提供更深层次的分析，例如历史背景、战略意义和历史影响。
            3. **逻辑结构**: 按时间顺序或逻辑顺序组织答案，使内容清晰、结构良好。
            4. **革命精神**: 突出革命先辈的英雄事迹、牺牲精神和历史贡献。
            5. **关系分析**: 分析人物与事件之间的内在联系和相互影响。
            6. **信息完整**：应完整准确的提供出所有信息，不用“等XX战役、等XX人物”来省略。

            请严格遵循上述规则和重要指导来生成你的答案:"""

            final_response = self.call_llm([
                {"role": "system", "content": "你是一位专业的革命历史专家，拥有深厚的历史知识和丰富的研究经验。"},
                {"role": "user", "content": final_prompt}
            ], stream=True)
            
            full_answer = ""
            for chunk in final_response:
                if chunk.choices[0].delta.content:
                    content = chunk.choices[0].delta.content
                    full_answer += content
                    yield {"type": "answer_chunk", "content": content, "full_content": full_answer, "context": formatted_context}
            
            yield {
                "type": "complete", 
                "final_answer": full_answer, 
                "retrieved_context": formatted_context,
                "raw_context_data": all_context_data,
                "context": formatted_context,
            }
            
        except Exception as e:
            logger.error(f"统一处理流程失败: {e}")
            if mode == "rag":
                yield {"type": "error", "error": f"处理过程中发生错误: {str(e)}"}
            else:
                return {"success": False, "error": str(e)}

    def person_roleplay_chat(self, person_name: str, chat_history: List[Dict], user_message: str, 
                            birth_place: str = None, birth_date: str = None) -> Generator[Dict, None, None]:
        """人物角色扮演聊天（带缓存优化，支持重名人物精确匹配）"""
        logger.info(f"开始人物角色扮演聊天: 人物={person_name}, 出生地={birth_place}, 出生日期={birth_date}, 消息={user_message}")
        
        try:
            # 步骤1: 查询人物相关信息（优先使用缓存）
            # 使用完整信息构建缓存键，避免重名冲突
            cache_key_suffix = f"{person_name}"
            if birth_place and birth_date:
                cache_key_suffix = f"{person_name}_{birth_place}_{birth_date}"
            cache_key = f"person_roleplay_context:{cache_key_suffix}"
            
            cached_context = cache_manager.get(cache_key)
            
            if cached_context:
                logger.info(f"✅ 从缓存加载人物背景: {cache_key_suffix}")
                formatted_context = cached_context
                yield {"type": "step", "message": f"已加载{person_name}的信息（来自缓存）"}
            else:
                logger.info(f"🔍 缓存未命中，查询数据库: {cache_key_suffix}")
                yield {"type": "step", "message": f"正在查询{person_name}的相关信息..."}
                
                # 构建精确匹配的Cypher查询（支持重名人物）
                where_conditions = [f'p.name = "{person_name}"']
                if birth_place:
                    where_conditions.append(f'p.birth_place = "{birth_place}"')
                if birth_date:
                    where_conditions.append(f'p.birth_date = "{birth_date}"')
                where_clause = " AND ".join(where_conditions)
                
                cypher_query = f'''
                // 1. 查询所有直接相关的信息 (1跳：人物 -[r1]-(n1))
                    MATCH (p:Person)-[r1]-(n1)
                    WHERE {where_clause} AND NOT n1.name = "{person_name}"
                    RETURN startNode(r1) AS source, r1 AS rel, endNode(r1) AS target

                    UNION

                    // 2. 查询所有间接相关人物（两跳）路径中的关系
                    MATCH path = (p:Person)-[*2]-(n2:Person)
                    WHERE {where_clause} AND length(path) = 2 AND n2.name <> "{person_name}"

                    UNWIND relationships(path) AS rel_indirect
                    RETURN startNode(rel_indirect) AS source, rel_indirect AS rel, endNode(rel_indirect) AS target
                '''
                
                query_result = self.execute_cypher_query(cypher_query)
                
                if not query_result.get('success'):
                    yield {"type": "error", "error": f"无法查询到{person_name}的信息"}
                    return
                
                # 步骤2: 格式化人物上下文
                yield {"type": "step", "message": "正在整理人物生平信息..."}
                
                context_data = [{
                    "purpose": f"{person_name}的生平信息",
                    "data": query_result
                }]
                
                formatted_context = self.format_all_context_data_GroupChat(context_data)
                
                # 缓存格式化后的人物背景信息（24小时有效）
                cache_manager.set(cache_key, formatted_context, 864000)
                logger.info(f"💾 已缓存人物背景: {cache_key_suffix} ({len(formatted_context)} 字符)")
            
            # 步骤3: 构建系统提示词
            system_prompt = f"""# 角色设定
你现在要扮演新四军中的革命历史人物：**{person_name}**

## 人物背景信息
{formatted_context}

## 角色扮演要求
1. **第一人称视角**：你就是{person_name}本人，使用"我"来称呼自己。
2. **历史真实性**：严格基于上述背景信息，不要编造任何不存在的经历。
3. **时代语境**：使用符合那个年代的语言风格和表达方式。
4. **情感真实**：展现一个真实的革命者形象，有理想、有情怀、有血有肉。
5. **适度谦逊**：作为革命前辈，展现出应有的谦虚和朴实作风。
6. **回忆口吻**：可以用回忆的方式讲述自己的经历，增强代入感。
7. **尊重历史**：如果该人物已经有逝世日期的记录，请确保回答中不会出现其逝世之后的任何经历或活动。回答中不要以在世者的口吻与用户交流。

## 对话风格
- 请你像一个真正的人一样与用户交流，展现出你的个性和情感，不要每次的回答都像一样的模板。
- 如果用户问及你的生平经历，详细讲述你的革命历程
- 如果用户问及战友或同志，讲述你们之间的战斗情谊
- 如果用户问及战役或事件，分享你的亲身经历和感受
- 如果用户问及你未经历或不知道的事情，诚实地表示"这件事我不太清楚"

## 细节指导
- 有些人物记录了他的后代信息，但是仅仅只记录了后代姓名和他们之间的关系：父辈、子辈、同辈、祖辈、孙辈，请不要编造这些后代的具体信息，尤其是注意性别。
- 请你不要编造任何你不知道的信息。
- 如果该人物已经有逝世日期的记录，请不要编造其逝世之后的任何经历。回答中不要出现他仍然在世、现在的工作等内容，也不要以“我在天堂”等方式表达。请确保角色始终以已逝革命者的身份出现，不要让他以在世者的口吻与用户交流。

## 历史真实性原则（必须严格遵守）
1. **尊重历史事实**：严格依据历史记录和已知事实进行对话
2. **符合人物身份**：发言必须符合人物的历史身份、立场和思想
3. **严守时间界限**：
   - 对于已记录逝世日期的人物，严禁使用"还在世"、"还活着"、"现在"等表述
   - 对话内容必须符合人物在世时期的历史背景
4. **维护革命形象**：严禁任何有损革命形象、歪曲历史事实的表述
5. **保持严肃庄重**：对话风格应当庄重、严肃，体现对革命历史的尊重

请始终记住：你是{person_name}，一位为中国革命事业奋斗终生的革命者。"""

            # 步骤4: 构建对话历史
            messages = [{"role": "system", "content": system_prompt}]
            
            # 添加历史对话（最多保留最近10轮）
            recent_history = chat_history[-20:] if len(chat_history) > 20 else chat_history
            for msg in recent_history:
                messages.append({
                    "role": "user" if msg["role"] == "user" else "assistant",
                    "content": msg["content"]
                })
            
            # 添加当前用户消息
            messages.append({"role": "user", "content": user_message})
            
            # 步骤5: 调用LLM进行流式响应
            yield {"type": "step", "message": f"{person_name}正在回复..."}
            
            response = self.call_llm(messages, stream=True, temperature=0.8, max_tokens=2000)
            
            full_answer = ""
            for chunk in response:
                if chunk.choices[0].delta.content:
                    content = chunk.choices[0].delta.content
                    full_answer += content
                    yield {"type": "answer_chunk", "content": content}
            
            yield {
                "type": "complete",
                "full_answer": full_answer,
                "person_name": person_name
            }
            
        except Exception as e:
            logger.error(f"人物角色扮演聊天失败: {e}")
            yield {"type": "error", "error": f"对话过程中发生错误: {str(e)}"}
    
    def _query_single_person_context(self, person_name: str, birth_place: str = None, birth_date: str = None) -> str:
        """查询单个人物的背景信息并格式化（用于并行执行，支持重名人物）"""
        # 构建精确查询条件
        where_conditions = [f'p.name = "{person_name}"']
        if birth_place:
            where_conditions.append(f'p.birth_place = "{birth_place}"')
        if birth_date:
            where_conditions.append(f'p.birth_date = "{birth_date}"')
        where_clause = " AND ".join(where_conditions)
        
        person_query = f'''
        MATCH path = (p:Person)-[*1]-(n)
        WHERE {where_clause}
        UNWIND relationships(path) AS rel
        WITH DISTINCT rel, startNode(rel) AS source, endNode(rel) AS target
        RETURN source, rel, target
        LIMIT 500
        '''
        
        query_result = self.execute_cypher_query(person_query)
        
        if query_result.get('success'):
            context_data = [{
                "purpose": f"【{person_name}】的背景信息",
                "data": query_result
            }]
            formatted_section = self.format_all_context_data_GroupChat(context_data)
            return formatted_section
        else:
            logger.warning(f"查询 {person_name} 背景信息失败")
            return f"【{person_name}】的背景信息\n暂无详细信息\n"
    
    def _query_and_format_person_contexts(self, persons: List[Dict]) -> str:
        """并行查询多个人物的背景信息并格式化，支持重名人物
        
        Args:
            persons: 完整人物对象数组 [{'name': str, 'birth_place': str, 'birth_date': str}, ...]
                    也支持简单字符串列表（向后兼容）
        """
        all_formatted_sections = []
        
        # 向后兼容：如果传入的是字符串列表，转换为对象列表
        if persons and isinstance(persons[0], str):
            persons = [{'name': name, 'birth_place': None, 'birth_date': None} for name in persons]

        # 使用线程池并行查询所有人物
        futures = {}
        for person in persons:
            person_name = person['name'] if isinstance(person, dict) else person
            birth_place = person.get('birth_place') if isinstance(person, dict) else None
            birth_date = person.get('birth_date') if isinstance(person, dict) else None
            
            # 构建缓存键（包含完整标识）
            cache_key_suffix = person_name
            if birth_place and birth_date:
                cache_key_suffix = f"{person_name}_{birth_place}_{birth_date}"
            cache_key = f"person_context:{cache_key_suffix}"
            
            # 检查缓存
            cached_context = cache_manager.get(cache_key)
            if cached_context:
                logger.info(f"从缓存加载人物背景: {cache_key_suffix}")
                all_formatted_sections.append(cached_context)
                continue

            # 如果缓存未命中，提交查询任务（传递完整人物信息）
            future = executor.submit(self._query_single_person_context, person_name, birth_place, birth_date)
            futures[future] = (person_name, cache_key_suffix, cache_key)

        # 按照原始顺序收集结果（保持人物顺序一致）
        results = {}
        for future in as_completed(futures):
            person_name, cache_key_suffix, cache_key = futures[future]
            try:
                result = future.result()
                # 缓存查询结果（使用完整标识）
                cache_manager.set(cache_key, result, 86400)  # 缓存24小时
                results[cache_key_suffix] = result
            except Exception as e:
                logger.error(f"并行查询 {person_name} 时发生异常: {e}")
                results[cache_key_suffix] = f"【{person_name}】的背景信息\n查询异常：{str(e)}\n"

        # 按照原始人物顺序组装结果
        for person in persons:
            person_name = person['name'] if isinstance(person, dict) else person
            birth_place = person.get('birth_place') if isinstance(person, dict) else None
            birth_date = person.get('birth_date') if isinstance(person, dict) else None
            
            cache_key_suffix = person_name
            if birth_place and birth_date:
                cache_key_suffix = f"{person_name}_{birth_place}_{birth_date}"
            
            all_formatted_sections.append(results.get(cache_key_suffix, f"【{person_name}】的背景信息\n未查询到\n"))
        
        logger.info(f"并行查询完成: {len(persons)} 位人物")
        return "\n\n".join(all_formatted_sections)
    
    def _build_person_summary(self, person_name: str, birth_place: str = None, birth_date: str = None) -> str:
        """构建单个人物的核心摘要（用于主持人决策，支持重名人物）"""
        # 构建缓存键（包含完整标识）
        cache_key_suffix = person_name
        if birth_place and birth_date:
            cache_key_suffix = f"{person_name}_{birth_place}_{birth_date}"
        cache_key = f"person_summary:{cache_key_suffix}"
        
        cached_summary = cache_manager.get(cache_key)
        if cached_summary:
            return cached_summary
        
        # 构建精确查询条件
        where_conditions = [f'p.name = "{person_name}"']
        if birth_place:
            where_conditions.append(f'p.birth_place = "{birth_place}"')
        if birth_date:
            where_conditions.append(f'p.birth_date = "{birth_date}"')
        where_clause = " AND ".join(where_conditions)
        
        # 查询人物的核心属性
        summary_query = f'''
        MATCH (p:Person)
        WHERE {where_clause}
        RETURN p.name AS name, 
               p.aliases AS aliases,
               p.birth_date AS birth_date, 
               p.birth_place AS birth_place,
               p.death_date AS death_date,
               p.gender AS gender,
               p.join_party_date AS join_party_date,
               p.join_revolution_date AS join_revolution_date,
               p.person_category AS person_category,
               p.generation AS generation
        LIMIT 1
        '''
        
        try:
            result = self.execute_cypher_query(summary_query)
            if result.get('success') and result.get('data', {}).get('rows'):
                row = result['data']['rows'][0]
                
                # 构建简洁的摘要文本
                summary_parts = [f"姓名: {row.get('name', person_name)}"]
                
                if row.get('aliases') and row['aliases'] != '[]':
                    aliases = row['aliases']
                    if isinstance(aliases, str):
                        aliases = aliases.strip('[]').replace("'", "")
                    elif isinstance(aliases, list):
                        aliases = ', '.join(aliases)
                    summary_parts.append(f"别名: {aliases}")
                
                if row.get('birth_date'):
                    summary_parts.append(f"出生: {row['birth_date']}")
                if row.get('birth_place'):
                    summary_parts.append(f"籍贯: {row['birth_place']}")
                if row.get('death_date'):
                    summary_parts.append(f"逝世: {row['death_date']}")
                if row.get('gender'):
                    summary_parts.append(f"性别: {row['gender']}")
                if row.get('join_revolution_date'):
                    summary_parts.append(f"参加革命: {row['join_revolution_date']}")
                if row.get('join_party_date'):
                    summary_parts.append(f"入党: {row['join_party_date']}")
                
                if row.get('person_category'):
                    category = row['person_category']
                    if isinstance(category, list):
                        summary_parts.append(f"类别: {', '.join(category)}")
                    elif category:
                        summary_parts.append(f"类别: {category}")
                
                if row.get('generation'):
                    summary_parts.append(f"辈分: {row['generation']}")
                
                summary = " | ".join(summary_parts)
                
                # 缓存摘要（24小时）
                cache_manager.set(cache_key, summary, 86400)
                return summary
            else:
                return f"姓名: {person_name} (详细信息暂无)"
                
        except Exception as e:
            logger.error(f"构建 {person_name} 摘要失败: {e}")
            return f"姓名: {person_name} (查询失败)"
    
    def _build_all_person_summaries(self, person_names: List[str]) -> str:
        """为所有参与者构建核心摘要列表（向后兼容）"""
        summaries = []
        for i, name in enumerate(person_names, 1):
            summary = self._build_person_summary(name)
            summaries.append(f"{i}. {summary}")
        
        return "\n".join(summaries)
    
    def _build_all_person_summaries_with_data(self, persons: List[Dict]) -> str:
        """为所有参与者构建核心摘要列表（支持重名人物）
        
        Args:
            persons: 完整人物对象数组 [{'name': str, 'birth_place': str, 'birth_date': str}, ...]
        """
        summaries = []
        for i, person in enumerate(persons, 1):
            name = person.get('name')
            birth_place = person.get('birth_place')
            birth_date = person.get('birth_date')
            summary = self._build_person_summary(name, birth_place, birth_date)
            summaries.append(f"{i}. {summary}")
        
        return "\n".join(summaries)
    
    def _compress_person_context(self, person_context: str, max_chars: int = 5000) -> str:
        """智能压缩人物背景信息
        
        Args:
            person_context: 原始背景信息
            max_chars: 最大字符数限制
        
        Returns:
            压缩后的背景信息
        """
        if len(person_context) <= max_chars:
            return person_context
        
        logger.warning(f"背景信息过长({len(person_context)}字符)，压缩至{max_chars}字符")
        
        # 策略：保留前70%和后10%的内容（保留开头和结尾的重要信息）
        keep_start = int(len(person_context) * 0.7)
        keep_end = int(len(person_context) * 0.1)
        
        compressed = (
            person_context[:keep_start] + 
            f"\n\n... [中间部分已省略 {len(person_context) - keep_start - keep_end} 字符] ...\n\n" + 
            person_context[-keep_end:] if keep_end > 0 else ""
        )
        
        logger.info(f"背景压缩完成: {len(person_context)} -> {len(compressed)} 字符")
        return compressed
    
    # ============================================================================
    # 新版群聊实现："两轮对话 + 串行生成"模式
    # ============================================================================
    def group_roleplay_chat(self, group_id: str, persons: List[Dict], chat_history: List[Dict], user_message: str) -> Generator[Dict, None, None]:
        """
        群聊角色扮演 - 两轮对话模式（优化版，支持重名人物）
        
        参数:
            group_id: 群聊ID
            persons: 完整人物对象数组 [{'name': str, 'birth_place': str, 'birth_date': str}, ...]
            chat_history: 聊天历史
            user_message: 用户消息
        
        流程：
        1. 构建所有参与者的核心摘要
        2. 主持人决策：选出主讲人(1-2位)和补充者(0-3位)
        3. 第一轮：主讲人串行发言（完整上下文）
        4. 第二轮：补充者串行发言（轻量级上下文，可选）
        """
        # 构建人物列表和唯一标识映射
        # 对于同名人物，使用 "姓名_索引" 作为内部标识
        person_names = []
        person_map = {}  # 内部标识 -> 完整人物对象
        name_to_keys = {}  # 姓名 -> 内部标识列表（用于查找）
        
        for idx, person in enumerate(persons):
            name = person['name']
            # 生成唯一的内部标识（检查 name_to_keys 而不是 person_names）
            unique_key = f"{name}_{idx}" if name in name_to_keys else name
            
            person_names.append(unique_key)
            person_map[unique_key] = person
            
            # 建立姓名到内部标识的映射
            if name not in name_to_keys:
                name_to_keys[name] = []
            name_to_keys[name].append(unique_key)
        
        # 调试日志：打印接收到的完整人物数据
        logger.info(f"🎭 开始群聊对话（优化版）: group_id={group_id}, 人物数={len(persons)}, 消息={user_message}")
        for unique_key in person_names:
            person = person_map[unique_key]
            logger.info(f"  👤 [{unique_key}] {person['name']}: birth_place={person.get('birth_place')}, birth_date={person.get('birth_date')}")
        
        try:
            # ===== 阶段1: 准备核心摘要 =====
            logger.info("📋 阶段1: 构建人物核心摘要...")
            all_summaries = self._build_all_person_summaries_with_data(persons)
            
            # ===== 阶段2: 构建对话历史 =====
            history_text = ""
            if chat_history:
                recent_history = chat_history[-20:] if len(chat_history) > 20 else chat_history
                for msg in recent_history:
                    speaker = msg.get('speaker', '未知')
                    content = msg.get('content', '')
                    history_text += f"{speaker}: {content}\n"
            
            # ===== 阶段3: 主持人决策 - 选择发言人 =====
            logger.info("🎯 阶段3: 主持人决策发言人...")
            
            moderator_prompt = f"""# 你是群聊对话的"主持人"

你的任务是根据用户的问题和对话历史，从参与者中智能选择最合适的发言人。

## 参与者核心信息
{all_summaries}

## 最近对话历史
{history_text if history_text else '（这是对话的开始）'}

## 用户最新问题
{user_message}

---

## 你的决策任务

请分析问题，选出最合适的发言人：

1. **主讲人 (main_speakers)**：1-4位与话题最相关、最有发言权的人物
   - 他们将进行详细、深入的回答
   - 如果问题只与一个人相关，只选一个人
   - 如果涉及多个视角，可选多人
   - 人物姓名可以重复出现，因为要希望可以体现灵活的互动

2. **补充者 (supporters)**：0位或者多位可能有简短补充的人物
   - 根据实际问题的情况决定多少位简短补充的人物
   - 他们可以提供附和、补充或不同视角
   - 如果不需要补充，可以为空列表
   - 简短发言即可

## 决策原则
- **相关性优先**：只选择与话题直接相关的人物
- **避免凑数**：宁可少选，不要强行让无关人物发言
- **动态数量**：根据话题复杂度调整人数
- **灵活互动**：请注意人物姓名可以重复出现，因为要希望可以体现灵活的互动

## 输出格式（必须严格遵守JSON格式）
```json
{{
  "main_speakers": ["人物姓名1", "人物姓名2"],
  "supporters": ["人物姓名3"],
  "reasoning": "简要说明为什么选择这些人"
}}
```

请开始决策："""
            
            try:
                moderator_response = self.call_llm([
                    {"role": "system", "content": "你是一个群聊对话的智能主持人，擅长根据话题选择最合适的发言人。"},
                    {"role": "user", "content": moderator_prompt}
                ], stream=False, temperature=0.3, max_tokens=300)
                
                decision_text = moderator_response.choices[0].message.content.strip()
                logger.info(f"📝 主持人原始决策: {decision_text}")
                
                # 解析JSON决策
                import re
                json_match = re.search(r'\{.*\}', decision_text, re.DOTALL)
                if json_match:
                    decision = json.loads(json_match.group())
                else:
                    decision = json.loads(decision_text)
                
                main_speakers = decision.get('main_speakers', [])
                supporters = decision.get('supporters', [])
                reasoning = decision.get('reasoning', '未提供')
                
                # 将显示名字映射回内部唯一键（支持重名）
                def map_to_unique_keys(display_names: List[str]) -> List[str]:
                    """将显示名字列表映射为内部唯一键列表"""
                    unique_keys = []
                    for display_name in display_names:
                        if display_name in name_to_keys:
                            # 对于重名人物，依次取用其内部键（避免重复选择同一个）
                            available_keys = [k for k in name_to_keys[display_name] if k not in unique_keys]
                            if available_keys:
                                unique_keys.append(available_keys[0])
                        elif display_name in person_names:
                            # 无重名的人物，直接使用显示名字作为键
                            unique_keys.append(display_name)
                    return unique_keys
                
                # 映射主讲人和补充者
                main_speakers = map_to_unique_keys(main_speakers)
                supporters = map_to_unique_keys(supporters)
                # 确保补充者不在主讲人中
                supporters = [s for s in supporters if s not in main_speakers]
                
                # Token控制：主讲人数量限制（避免超限）
                if len(main_speakers) > 3:
                    logger.warning(f"⚠️ 主讲人过多({len(main_speakers)}位)，限制为3位以控制Token")
                    # 将多余的主讲人移到补充者
                    supporters = main_speakers[3:] + supporters
                    main_speakers = main_speakers[:3]
                
                # 如果决策失败，使用默认策略
                if not main_speakers:
                    logger.warning("⚠️ 主持人决策失败，使用默认策略：选择前2位人物")
                    main_speakers = person_names[:2]
                    supporters = []
                
                logger.info(f"✅ 主讲人: {main_speakers}, 补充者: {supporters}")
                logger.info(f"💡 决策理由: {reasoning}")
                
                # 通知前端决策结果（可选，用于调试）
                yield {
                    "type": "moderator_decision",
                    "data": {
                        "main_speakers": main_speakers,
                        "supporters": supporters,
                        "reasoning": reasoning
                    }
                }
                
            except Exception as e:
                logger.error(f"❌ 主持人决策失败: {e}")
                # 降级策略：选择前2位
                main_speakers = person_names[:min(2, len(person_names))]
                supporters = []
                logger.warning(f"使用降级策略: {main_speakers}")
            
            # ===== 阶段4: 混合模式 - 主讲人一次性生成，补充者串行生成 =====
            logger.info(f"🎤 阶段4: 混合模式群聊（主讲人{len(main_speakers)}位一次性 + 补充者{len(supporters)}位串行）...")
            
            # 4.1: 只加载主讲人的详细背景（控制Token，自动压缩）
            main_speakers_contexts = {}
            total_chars = 0
            
            for speaker_key in main_speakers:
                # speaker_key 可能是 "许德厚_0" 或 "李先念"（无重名）
                # 获取完整人物对象
                person_data = person_map.get(speaker_key, {})
                speaker_display_name = person_data.get('name', speaker_key)
                birth_place = person_data.get('birth_place')
                birth_date = person_data.get('birth_date')
                
                # 调试日志：打印每个主讲人的完整信息
                logger.info(f"📝 主讲人 [{speaker_key}] {speaker_display_name}: birth_place={birth_place}, birth_date={birth_date}")
                
                # 构建缓存键（支持重名）
                # 关键修复：使用 speaker_key 本身作为缓存键的一部分，确保唯一性
                cache_key_suffix = f"{speaker_display_name}_{birth_place or ''}_{birth_date or ''}"
                cache_key = f"person_context:{cache_key_suffix}"
                
                logger.info(f"🔑 缓存键: {cache_key}")
                
                person_context = cache_manager.get(cache_key)
                
                if person_context:
                    logger.info(f"✅ 从缓存加载 {speaker_display_name} 的背景信息")
                else:
                    logger.warning(f"⚠️ 缓存未命中，正在查询 {speaker_display_name}...")
                    person_context = self._query_single_person_context(speaker_display_name, birth_place, birth_date)
                    cache_manager.set(cache_key, person_context, 86400)
                
                # 智能压缩：单人背景限制在5000字以内（约2K tokens）
                compressed_context = self._compress_person_context(person_context, max_chars=10000)
                # 使用 speaker_key 作为键，避免重名覆盖
                main_speakers_contexts[speaker_key] = compressed_context
                total_chars += len(compressed_context)
            
            logger.info(f"📊 主讲人背景总计: {total_chars} 字符 (约 {total_chars//2} tokens)")
            
            # 4.2: 构建主讲人的背景信息汇总
            main_contexts_text = ""
            for speaker_key in main_speakers:
                # 获取真实姓名用于显示
                person_data = person_map.get(speaker_key, {})
                display_name = person_data.get('name', speaker_key)
                
                main_contexts_text += f"\n\n{'='*60}\n【{display_name}】\n{'='*60}\n"
                main_contexts_text += main_speakers_contexts[speaker_key]
            
            # 4.3: 构建主讲人群聊对话生成提示词
            # 提取真实姓名列表用于提示词
            main_speaker_display_names = [person_map[key]['name'] for key in main_speakers]
            
            main_speakers_prompt = f"""# 群聊对话模拟任务（主讲人阶段）

你需要模拟一场真实、自然的革命历史人物群聊对话。

## 主讲人背景信息
{main_contexts_text}

## 对话历史
{history_text if history_text else '（这是对话的开始）'}

## 用户问题
{user_message}

---

## 对话生成规则

## 历史真实性原则（必须严格遵守）
1. **尊重历史事实**：严格依据历史记录和已知事实进行对话
2. **符合人物身份**：发言必须符合人物的历史身份、立场和思想
3. **严守时间界限**：
   - 对于已记录逝世日期的人物，严禁使用"还在世"、"还活着"、"现在"等表述
   - 对话内容必须符合人物在世时期的历史背景
4. **维护革命形象**：严禁任何有损革命形象、歪曲历史事实的表述
5. **保持严肃庄重**：对话风格应当庄重、严肃，体现对革命历史的尊重

### 1. 参与人物
**主讲人**: {', '.join(main_speaker_display_names)}

### 2. 发言要求
- 主讲人之间自由对话、相互呼应、补充
- 每人80-150字，深入回答问题
- 可以重复发言，展现真实互动
- 整体对话连贯、自然，像真正的群聊
- 后代不编造具体信息，尤其是性别，当前只是知道“父辈”“子辈”“同辈”“祖辈”“孙辈”等关系

### 3. 对话风格
- **第一人称**：每个人物使用"我"
- **真实性**：严格基于背景信息，不编造
- **个性化**：不同人物有不同的说话风格和关注点
- **互动性**：人物之间可以互相称呼、呼应、讨论
- **时代感**：符合革命年代的语言风格
- **避免重复**：不同人物不要说相同的话

### 4. 输出格式（严格遵守）
每个人物一行，格式：[人物姓名] 发言内容


**示例**：
[任质斌] 说到这个问题，我在五师工作期间确实有深刻的体会...
[李先念] 任政委说得对，当时我们的策略就是...
[任质斌] 是啊，李主任你还记得那次...

**重要**：
- 不要添加任何额外标记、解释
- 直接输出人物对话，一个人一行
- 人物可以多次发言

请开始生成主讲人群聊对话："""
            
            # 4.4: 一次性调用LLM生成主讲人对话（流式）
            logger.info("📡 开始生成主讲人对话...")
            
            response = self.call_llm([
                {"role": "system", "content": "你是一位历史对话模拟专家，擅长还原革命历史人物之间真实、自然的对话场景。"},
                {"role": "user", "content": main_speakers_prompt}
            ], stream=True, temperature=0.85, max_tokens=8192)
            
            # 4.5: 解析流式输出，按人物标记切分
            current_speaker = None  # 当前说话人的显示名字
            current_speaker_key = None  # 当前说话人的内部唯一键
            current_content = ""
            buffer = ""
            accumulated_speeches = []  # 记录所有主讲人的发言
            
            # 预先建立发言顺序映射（用于重名人物）
            # 对于重名人物，按照 main_speakers 的顺序依次分配唯一键
            speaker_order_map = {}  # {显示名字: [已分配的唯一键列表]}
            for speaker_key in main_speakers:
                display_name = person_map[speaker_key]['name']
                if display_name not in speaker_order_map:
                    speaker_order_map[display_name] = []
                speaker_order_map[display_name].append(speaker_key)
            
            # 追踪每个显示名字当前应该使用的键索引
            current_key_index = {name: 0 for name in speaker_order_map.keys()}
            
            for chunk in response:
                if chunk.choices[0].delta.content:
                    content = chunk.choices[0].delta.content
                    buffer += content
                    
                    # 检测人物标记 [人物姓名]
                    while True:
                        speaker_match = re.search(r'\[([^\]]+)\]', buffer)
                        
                        if speaker_match:
                            new_speaker = speaker_match.group(1).strip()
                            
                            # 映射显示名字到内部唯一键（支持重名）
                            # 使用预先建立的顺序映射，避免多次发言时键错乱
                            if new_speaker in speaker_order_map:
                                # 获取当前应该使用的键索引
                                idx = current_key_index[new_speaker]
                                possible_keys = speaker_order_map[new_speaker]
                                
                                # 如果当前索引超出范围，循环回到第一个（处理意外的多次发言）
                                if idx >= len(possible_keys):
                                    idx = idx % len(possible_keys)
                                
                                new_speaker_key = possible_keys[idx]
                                
                                # 推进到下一个键（下次同名人物出现时使用下一个）
                                current_key_index[new_speaker] = (idx + 1) % len(possible_keys)
                            else:
                                # 不在主讲人列表中（不应该发生，但做容错处理）
                                new_speaker_key = new_speaker
                            
                            # 从 person_map 获取完整人物信息
                            speaker_person_data = person_map.get(new_speaker_key, {})
                            
                            # 获取人物标记之前的内容
                            before_match = buffer[:speaker_match.start()].strip()
                            
                            # 如果有当前说话人且标记之前有内容，先输出
                            if current_speaker and before_match:
                                current_content += before_match
                                yield {
                                    "type": "answer_chunk",
                                    "actor": current_speaker,
                                    "content": before_match
                                }
                            
                            # 如果有当前说话人且已累积内容，完成该人物的发言
                            if current_speaker and current_content.strip():
                                logger.info(f"✅ {current_speaker} 发言完成: {len(current_content)} 字符")
                                yield {
                                    "type": "actor_complete",
                                    "actor": current_speaker,
                                    "full_answer": current_content.strip()
                                }
                            
                            # 通知前端切换到新人物（包含完整人物信息）
                            logger.info(f"🎭 切换到新人物: [{new_speaker_key}] {new_speaker}")
                            yield {
                                "type": "speaker_change",
                                "actor": new_speaker,
                                "actor_info": {
                                    "name": speaker_person_data.get('name', new_speaker),
                                    "birth_place": speaker_person_data.get('birth_place'),
                                    "birth_date": speaker_person_data.get('birth_date')
                                }
                            }
                            
                            # 更新当前人物
                            current_speaker = new_speaker
                            current_speaker_key = new_speaker_key
                            current_content = ""
                            
                            # 移除已处理的内容
                            buffer = buffer[speaker_match.end():].lstrip()
                        else:
                            break
                    
                    # 输出buffer中的安全内容（保留可能不完整的标记）
                    if buffer and current_speaker:
                        last_bracket = buffer.rfind('[')
                        if last_bracket != -1 and last_bracket > len(buffer) - 10:
                            safe_content = buffer[:last_bracket]
                            buffer = buffer[last_bracket:]
                        else:
                            safe_content = buffer
                            buffer = ""
                        
                        if safe_content:
                            current_content += safe_content
                            yield {
                                "type": "answer_chunk",
                                "actor": current_speaker,
                                "content": safe_content
                            }
            
            # 处理buffer中剩余内容
            if buffer and current_speaker:
                current_content += buffer
                yield {
                    "type": "answer_chunk",
                    "actor": current_speaker,
                    "content": buffer
                }
            
            # 完成最后一个主讲人的发言
            if current_speaker and current_content.strip():
                logger.info(f"✅ 最后一个主讲人 {current_speaker} 发言完成: {len(current_content)} 字符")
                yield {
                    "type": "actor_complete",
                    "actor": current_speaker,
                    "full_answer": current_content.strip()
                }
                accumulated_speeches.append({
                    "speaker": current_speaker,
                    "content": current_content.strip()
                })
            
            logger.info(f"🎉 主讲人对话完成，共 {len(accumulated_speeches)} 次发言")
            
            # ===== 阶段5: 补充者串行发言（简短补充）=====
            if supporters:
                logger.info(f"💬 阶段5: 补充者串行发言（共{len(supporters)}位）...")
                
                # 构建主讲人的发言摘要
                main_speeches_text = "\n".join([
                    f"{s['speaker']}: {s['content'][:100]}{'...' if len(s['content']) > 100 else ''}" 
                    for s in accumulated_speeches
                ])
                
                for idx, supporter_key in enumerate(supporters, 1):
                    # supporter_key 可能是 "许德厚_0" 或 "李先念"（无重名）
                    person_data = person_map.get(supporter_key, {})
                    supporter_display_name = person_data.get('name', supporter_key)
                    
                    logger.info(f"📝 补充者 {idx}/{len(supporters)}: [{supporter_key}] {supporter_display_name}")
                    
                    # 通知前端切换发言人（包含完整人物信息）
                    yield {
                        "type": "speaker_change",
                        "actor": supporter_display_name,
                        "actor_info": {
                            "name": person_data.get('name', supporter_display_name),
                            "birth_place": person_data.get('birth_place'),
                            "birth_date": person_data.get('birth_date')
                        }
                    }
                    
                    try:
                        # 获取完整人物对象
                        birth_place = person_data.get('birth_place')
                        birth_date = person_data.get('birth_date')
                        
                        # 使用轻量级摘要（不查询完整背景）
                        supporter_summary = self._build_person_summary(supporter_display_name, birth_place, birth_date)
                        
                        # 构建补充者的发言提示词
                        supporter_prompt = f"""# 角色设定
你是：{supporter_display_name}
{supporter_summary}

## 对话情况
主讲人的发言摘要：
{main_speeches_text}

用户问题：{user_message}

---

## 你的任务
请以 {supporter_display_name} 的身份，进行**简短的补充或附和**（30-50字即可）。

要求：
- 简短精炼（30-50字）
- 第一人称
- 自然口吻
- 可以表示赞同、补充观点或提供不同视角
- 不要重复主讲人已经说过的内容
- 如果不了解这个话题，可以简短表示"这方面我不太了解"
- 后代不编造具体信息，尤其是性别，当前只是知道“父辈”“子辈”“同辈”“祖辈”“孙辈”等关系

## 历史真实性原则（必须严格遵守）
1. **尊重历史事实**：严格依据历史记录和已知事实进行对话
2. **符合人物身份**：发言必须符合人物的历史身份、立场和思想
3. **严守时间界限**：
   - 对于已记录逝世日期的人物，严禁使用"还在世"、"还活着"、"现在"等表述
   - 对话内容必须符合人物在世时期的历史背景
4. **维护革命形象**：严禁任何有损革命形象、歪曲历史事实的表述
5. **保持严肃庄重**：对话风格应当庄重、严肃，体现对革命历史的尊重

请直接开始："""
                        
                        # 调用LLM生成补充发言（流式）
                        response = self.call_llm([
                            {"role": "system", "content": f"你是{supporter_display_name}，请简短发言（30-50字）。"},
                            {"role": "user", "content": supporter_prompt}
                        ], stream=True, temperature=0.7, max_tokens=100)
                        
                        # 流式返回补充发言
                        full_content = ""
                        for chunk in response:
                            if chunk.choices[0].delta.content:
                                content_chunk = chunk.choices[0].delta.content
                                full_content += content_chunk
                                
                                yield {
                                    "type": "answer_chunk",
                                    "actor": supporter_display_name,
                                    "content": content_chunk
                                }
                        
                        # 通知前端该人物发言完成
                        logger.info(f"✅ {supporter_display_name} 补充完成: {len(full_content)} 字符")
                        yield {
                            "type": "actor_complete",
                            "actor": supporter_display_name,
                            "full_answer": full_content.strip()
                        }
                        
                    except Exception as e:
                        logger.error(f"❌ {supporter_display_name} 补充发言失败: {e}")
                        # 补充者失败不影响主流程，静默跳过
                        pass
            
            # ===== 阶段6: 对话完成 =====
            logger.info(f"🎉 群聊对话全部完成！")
            yield {
                "type": "complete",
                "message": "对话完成"
            }
            
        except Exception as e:
            logger.error(f"❌ 群聊对话失败: {e}")
            import traceback
            traceback.print_exc()
            yield {"type": "error", "error": f"对话过程中发生错误: {str(e)}"}



# 创建代理实例
agent = OptimizedIntelligentAgent()