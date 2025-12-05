from flask import Flask, request, jsonify, Response
from flask_cors import CORS
import logging
import json
from datetime import datetime
import traceback

# 导入模块
from config import config
from cache import cache_manager
from neo4j_driver import driver
from agent import OptimizedIntelligentAgent, executor
from utils import generate_cache_key

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# 单独设置 Neo4j 驱动的日志级别
logging.getLogger("neo4j").setLevel(logging.WARNING)
logging.getLogger("neo4j.io").setLevel(logging.CRITICAL)

# Flask 应用初始化
app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}}, supports_credentials=True,
    allow_headers=["Content-Type", "Authorization", "Cache-Control"],
    methods=["GET", "POST", "OPTIONS"])

# 创建代理实例
agent = OptimizedIntelligentAgent()

# --- API 路由 ---
@app.route('/graph', methods=['POST'])
def get_graph_data():
    """原始图数据API"""
    try:
        data = request.get_json()
        cypher_query = data.get('cypher', 'MATCH p=(n)-[r]->(m) RETURN p LIMIT 10')
        logger.info(f"收到 Cypher 查询请求: {cypher_query}")
        
        cache_key = generate_cache_key("graph", cypher_query)
        cached_result = cache_manager.get(cache_key)
        if cached_result:
            logger.info("从缓存返回查询结果")
            return jsonify(json.loads(cached_result))
        
        result = agent.execute_cypher_query(cypher_query)
        if result['success']:
            result_data = {"type": result["type"], "data": result["data"]}
            cache_manager.set(cache_key, json.dumps(result_data, ensure_ascii=False), config.QUERY_CACHE_TTL)
            logger.info("Cypher 查询执行成功，返回数据")
            return jsonify(result_data)
        else:
            return jsonify({"error": result["error"]}), 500

    except Exception as e:
        logger.error("原生 Cypher 查询失败", exc_info=True)
        return jsonify({"error": f"内部服务器错误: {type(e).__name__}"}), 500

@app.route('/ai/nl2cypher', methods=['POST'])
def natural_language_to_cypher():
    """优化的自然语言到Cypher查询转换"""
    try:
        data = request.get_json()
        question = data.get('question', '')
        
        logger.info(f"收到 NL2Cypher 请求: {question}")
        
        if not question:
            return jsonify({"error": "问题不能为空"}), 400
        
        cache_key = generate_cache_key("nl2cypher", question)
        cached_result = cache_manager.get(cache_key)
        if cached_result:
            logger.info("从缓存返回 NL2Cypher 结果")
            return jsonify(json.loads(cached_result))
        
        result = None
        for response_chunk in agent.unified_nl2cypher_and_rag(question, mode="nl2cypher"):
            if isinstance(response_chunk, dict) and response_chunk.get("success") is not None:
                result = response_chunk
                break
        
        if result is None:
            result = {"success": False, "error": "处理超时或失败"}
        
        if result.get("success"):
            cache_manager.set(cache_key, json.dumps(result, ensure_ascii=False), config.QUERY_CACHE_TTL)
        
        logger.info(f"NL2Cypher 处理完成: success={result.get('success')}")
        return jsonify(result)
        
    except Exception as e:
        logger.error("NL2Cypher 处理失败", exc_info=True)
        return jsonify({"error": f"内部服务器错误: {str(e)}"}), 500

@app.route('/ai/rag', methods=['POST'])
def intelligent_rag_answer():
    """优化的智能 RAG 问答 - 流式响应"""
    try:
        data = request.get_json()
        question = data.get('question', '')
        
        logger.info(f"收到智能 RAG 请求: {question}")
        
        if not question:
            return jsonify({"error": "问题不能为空"}), 400
        
        def generate_stream():
            """生成流式响应"""
            try:
                yield 'event: start\ndata: {"type": "start"}\n\n'
                
                for response_chunk in agent.unified_nl2cypher_and_rag(question, mode="rag"):
                    event_type = response_chunk.get('type', 'message')
                    data = json.dumps(response_chunk, ensure_ascii=False)
                    message = f'event: {event_type}\ndata: {data}\n\n'
                    yield message
                    
                yield 'event: complete\ndata: {"type": "complete"}\n\n'
                
            except Exception as e:
                logger.error(f"RAG 流式处理失败: {e}")
                error_data = json.dumps({
                    'type': 'error',
                    'error': str(e)
                }, ensure_ascii=False)
                yield f'event: error\ndata: {error_data}\n\n'
        
        logger.info("开始 RAG 流式响应")
        response = Response(
            generate_stream(),
            mimetype='text/event-stream',
            headers={
                'Cache-Control': 'no-cache, no-transform',
                'Connection': 'keep-alive',
                'X-Accel-Buffering': 'no',
                'Content-Type': 'text/event-stream; charset=utf-8',
                'Access-Control-Allow-Origin': '*',
                'Access-Control-Allow-Headers': 'Content-Type, Cache-Control',
                'Access-Control-Allow-Methods': 'POST, OPTIONS'
            }
        )
        return response
        
    except Exception as e:
        logger.error("RAG 请求处理失败", exc_info=True)
        return jsonify({"error": f"内部服务器错误: {str(e)}"}), 500

@app.route('/ai/person_chat', methods=['POST'])
def person_chat():
    """人物角色扮演聊天 - 流式响应"""
    try:
        data = request.get_json()
        # 支持传递完整人物对象或仅person_name（向后兼容）
        person_data = data.get('person_data', None)
        person_name = data.get('person_name', '')
        chat_history = data.get('chat_history', [])
        user_message = data.get('user_message', '')
        
        # 如果传递了person_data，使用完整对象；否则降级使用person_name
        if person_data:
            person_name = person_data.get('name', '')
            birth_place = person_data.get('birth_place', None)
            birth_date = person_data.get('birth_date', None)
            logger.info(f"收到人物聊天请求(完整对象): 人物={person_name}, 出生地={birth_place}, 出生日期={birth_date}, 消息={user_message}")
        else:
            birth_place = None
            birth_date = None
            logger.info(f"收到人物聊天请求(仅名称): 人物={person_name}, 消息={user_message}")
        
        if not person_name or not user_message:
            return jsonify({"error": "人物名称和用户消息不能为空"}), 400
        
        def generate_stream():
            """生成流式响应"""
            try:
                yield 'event: start\ndata: {"type": "start"}\n\n'
                
                # 传递完整人物信息给agent
                for response_chunk in agent.person_roleplay_chat(person_name, chat_history, user_message, birth_place, birth_date):
                    event_type = response_chunk.get('type', 'message')
                    data = json.dumps(response_chunk, ensure_ascii=False)
                    message = f'event: {event_type}\ndata: {data}\n\n'
                    yield message
                    
                yield 'event: complete\ndata: {"type": "complete"}\n\n'
                
            except Exception as e:
                logger.error(f"人物聊天流式处理失败: {e}")
                error_data = json.dumps({
                    'type': 'error',
                    'error': str(e)
                }, ensure_ascii=False)
                yield f'event: error\ndata: {error_data}\n\n'
        
        logger.info("开始人物聊天流式响应")
        response = Response(
            generate_stream(),
            mimetype='text/event-stream',
            headers={
                'Cache-Control': 'no-cache, no-transform',
                'Connection': 'keep-alive',
                'X-Accel-Buffering': 'no',
                'Content-Type': 'text/event-stream; charset=utf-8',
                'Access-Control-Allow-Origin': '*',
                'Access-Control-Allow-Headers': 'Content-Type, Cache-Control',
                'Access-Control-Allow-Methods': 'POST, OPTIONS'
            }
        )
        return response
        
    except Exception as e:
        logger.error("人物聊天请求处理失败", exc_info=True)
        return jsonify({"error": f"内部服务器错误: {str(e)}"}), 500

@app.route('/api/persons/group-chat-candidates', methods=['GET'])
def get_group_chat_candidates():
    """获取可用于群聊的人物列表（新四军五师前辈）- 2小时缓存"""
    try:
        logger.info("收到获取群聊候选人物请求")
        
        # 检查缓存
        cache_key = "group_chat_candidates"
        cached_result = cache_manager.get(cache_key)
        if cached_result:
            logger.info("从缓存返回群聊候选人物列表")
            return jsonify(json.loads(cached_result))
        
        # 执行Cypher查询获取所有新四军五师前辈和后辈（包含birth_place用于重名区分）
        cypher_query = '''
        MATCH (n:Person) 
        WHERE "新四军第五师前辈" IN n.person_category OR n.person_category CONTAINS "新四军第五师前辈" OR n.generation CONTAINS '子辈' OR n.generation CONTAINS '孙辈'
        RETURN n.name AS name, n.aliases AS aliases, n.birth_date AS birth_date, n.death_date AS death_date, n.birth_place AS birth_place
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
                    "death_date": record["death_date"] if record["death_date"] else "",
                    "birth_place": record["birth_place"] if record["birth_place"] else ""
                }
                persons.append(person)
        
        response_data = {
            "success": True,
            "count": len(persons),
            "persons": persons
        }
        
        # 缓存2小时 (7200秒)
        cache_manager.set(cache_key, json.dumps(response_data, ensure_ascii=False), 3600000)
        
        logger.info(f"成功获取 {len(persons)} 位候选人物（已缓存2小时）")
        return jsonify(response_data)
        
    except Exception as e:
        logger.error("获取群聊候选人物失败", exc_info=True)
        return jsonify({"error": f"获取候选人物失败: {str(e)}"}), 500

@app.route('/ai/group_chat/init', methods=['POST'])
def init_group_chat():
    """初始化群聊 - 异步预加载人物背景信息并缓存（支持重名人物）"""
    try:
        logger.info(f"初始化群聊请求方法: {request.method}")

        data = request.get_json()
        persons = data.get('persons', [])  # 完整人物对象数组
        person_names = data.get('person_names', [])  # 向后兼容：姓名数组
        group_id = data.get('group_id', '')
        
        # 如果没有传递完整对象，构造简单对象（向后兼容）
        if not persons and person_names:
            persons = [{'name': name, 'birth_place': None, 'birth_date': None} for name in person_names]
        
        person_count = len(persons)
        person_names_display = [p['name'] for p in persons]

        logger.info(f"初始化群聊: group_id={group_id}, 人物={person_names_display}, 人物数={person_count}")

        if not persons or person_count < 2:
            logger.warning("群聊至少需要2个人物")
            return jsonify({"error": "群聊至少需要2个人物"}), 400

        if not group_id:
            logger.warning("缺少群聊ID")
            return jsonify({"error": "缺少群聊ID"}), 400

        # 异步加载背景信息（支持重名人物）
        def load_and_cache_context():
            try:
                # 为每个人物单独查询并缓存背景信息
                for person in persons:
                    person_name = person['name']
                    birth_place = person.get('birth_place')
                    birth_date = person.get('birth_date')
                    
                    # 构建缓存键（始终包含出生地和出生日期，即使为空）
                    cache_key_suffix = f"{person_name}_{birth_place or ''}_{birth_date or ''}"
                    cache_key = f"person_context:{cache_key_suffix}"
                    logger.info(f"🔑 初始化缓存键: {cache_key}")
                    
                    # 检查是否已缓存
                    if cache_manager.get(cache_key):
                        logger.info(f"✅ {person_name} 的背景信息已存在于缓存")
                        continue
                    
                    # 查询并缓存
                    logger.info(f"🔍 正在预加载 {person_name} 的背景信息...")
                    person_context = agent._query_single_person_context(person_name, birth_place, birth_date)
                    cache_manager.set(cache_key, person_context, 86400)  # 缓存24小时
                    logger.info(f"💾 已缓存 {person_name} 的背景信息")
                
                logger.info(f"✅ 群聊背景信息预加载完成: {group_id}")
            except Exception as e:
                logger.error(f"异步加载背景信息失败: {e}")

        executor.submit(load_and_cache_context)

        # 立即返回响应
        return jsonify({
            "success": True,
            "message": "群聊初始化已开始，背景信息正在加载。",
            "group_id": group_id
        })

    except Exception as e:
        logger.error("初始化群聊失败", exc_info=True)
        return jsonify({"error": f"初始化失败: {str(e)}"}), 500

@app.route('/ai/group_chat', methods=['POST'])
def group_chat():
    """群聊角色扮演 - 自然对话模式（支持重名人物）"""
    try:
        data = request.get_json()
        group_id = data.get('group_id', '')
        persons = data.get('persons', [])  # 完整人物对象数组 [{name, birth_place, birth_date}, ...]
        person_names = data.get('person_names', [])  # 向后兼容：姓名数组
        chat_history = data.get('chat_history', [])
        user_message = data.get('user_message', '')
        
        # 如果没有传递完整对象，构造简单对象（向后兼容）
        if not persons and person_names:
            persons = [{'name': name, 'birth_place': None, 'birth_date': None} for name in person_names]
        
        logger.info(f"收到群聊请求: group_id={group_id}, 消息={user_message}, 人物数={len(persons)}")
        
        if not persons or not user_message:
            return jsonify({"error": "人物列表和用户消息不能为空"}), 400
        
        if len(persons) < 2:
            return jsonify({"error": "群聊至少需要2个人物"}), 400
        
        def generate_stream():
            """生成流式响应"""
            try:
                yield 'event: start\ndata: {"type": "start"}\n\n'
                
                # 传递完整人物对象数组给 agent
                for response_chunk in agent.group_roleplay_chat(group_id, persons, chat_history, user_message):
                    # logger.debug(f"流式响应数据: {response_chunk}")  # 添加调试日志
                    event_type = response_chunk.get('type', 'message')
                    data = json.dumps(response_chunk, ensure_ascii=False)
                    message = f'event: {event_type}\ndata: {data}\n\n'
                    yield message
                    
                yield 'event: complete\ndata: {"type": "complete"}\n\n'
                
            except Exception as e:
                logger.error(f"群聊流式处理失败: {e}")
                error_data = json.dumps({
                    'type': 'error',
                    'error': str(e)
                }, ensure_ascii=False)
                yield f'event: error\ndata: {error_data}\n\n'
        
        logger.info("开始群聊流式响应")
        response = Response(
            generate_stream(),
            mimetype='text/event-stream',
            headers={
                'Cache-Control': 'no-cache, no-transform',
                'Connection': 'keep-alive',
                'X-Accel-Buffering': 'no',
                'Content-Type': 'text/event-stream; charset=utf-8',
                'Access-Control-Allow-Origin': '*',
                'Access-Control-Allow-Headers': 'Content-Type, Cache-Control',
                'Access-Control-Allow-Methods': 'POST, OPTIONS'
            }
        )
        return response
        
    except Exception as e:
        logger.error("群聊请求处理失败", exc_info=True)
        return jsonify({"error": f"内部服务器错误: {str(e)}"}), 500

@app.route('/ai/schema', methods=['GET'])
def get_schema():
    """获取知识图谱模式信息"""
    logger.info("收到模式请求")
    try:
        schema = agent.get_schema_cached()
        logger.info("成功检索并返回模式")
        return jsonify({"success": True, "schema": schema})
            
    except Exception as e:
        logger.error("模式请求处理失败", exc_info=True)
        return jsonify({"error": f"内部服务器错误: {str(e)}"}), 500

@app.route('/ai/debug/entities', methods=['POST'])
def debug_entity_extraction():
    """调试实体提取功能"""
    try:
        data = request.get_json()
        question = data.get('question', '')
        
        if not question:
            return jsonify({"error": "问题不能为空"}), 400
        
        entities = agent.extract_entities_cached(question)
        
        return jsonify({
            "success": True,
            "question": question,
            "entities": entities,
            "error": None
        })
        
    except Exception as e:
        logger.error("实体提取调试失败", exc_info=True)
        return jsonify({"error": f"实体提取失败: {str(e)}"}), 500

@app.route('/admin/cache/status', methods=['GET'])
def cache_status():
    """缓存状态监控"""
    try:
        if cache_manager.cache_enabled:
            info = cache_manager.redis_client.info()
            return jsonify({
                "cache_type": "Redis",
                "status": "已连接",
                "used_memory": info.get("used_memory_human", "N/A"),
                "connected_clients": info.get("connected_clients", 0),
                "total_commands_processed": info.get("total_commands_processed", 0)
            })
        else:
            return jsonify({
                "cache_type": "内存",
                "status": "活跃",
                "cache_size": len(cache_manager.memory_cache),
                "cached_keys": list(cache_manager.memory_cache.keys())
            })
    except Exception as e:
        logger.error("获取缓存状态失败", exc_info=True)
        return jsonify({"error": f"获取缓存状态失败: {str(e)}"}), 500

@app.route('/admin/cache/clear', methods=['POST'])
def clear_cache():
    """清除缓存"""
    try:
        if cache_manager.cache_enabled:
            cache_manager.redis_client.flushdb()
            message = "Redis 缓存已清除"
        else:
            cache_manager.memory_cache.clear()
            message = "内存缓存已清除"
        
        agent._schema_cache = None
        agent._schema_cache_time = None
        
        logger.info(message)
        return jsonify({"success": True, "message": message})
        
    except Exception as e:
        logger.error("清除缓存失败", exc_info=True)
        return jsonify({"error": f"清除缓存失败: {str(e)}"}), 500

@app.route('/health', methods=['GET'])
def health_check():
    """健康检查 - 增强版"""
    health_status = {
        "status": "健康",
        "timestamp": datetime.now().isoformat(),
        "services": {}
    }
    
    # 检查数据库连接
    try:
        with driver.session() as session:
            result = session.run("RETURN 1").single()
            if result:
                health_status["services"]["database"] = "已连接"
            else:
                health_status["services"]["database"] = "响应异常"
                health_status["status"] = "部分健康"
    except Exception as e:
        logger.error(f"数据库健康检查失败: {e}")
        health_status["services"]["database"] = f"连接失败: {str(e)[:50]}"
        health_status["status"] = "不健康"
    
    # 检查AI服务（快速测试，不影响主要状态）
    try:
        test_response = agent.call_llm(
            messages=[{"role": "user", "content": "Hello"}],
            max_tokens=5
        )
        health_status["services"]["ai_service"] = "已连接"
    except Exception as e:
        logger.warning(f"AI服务健康检查失败: {e}")
        health_status["services"]["ai_service"] = f"异常: {str(e)[:50]}"
        # AI服务失败不影响整体健康状态
    
    # 检查缓存
    health_status["services"]["cache"] = "已连接" if cache_manager.cache_enabled else "内存回退"
    
    status_code = 200 if health_status["status"] == "健康" else 503
    return jsonify(health_status), status_code

@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "API 未找到"}), 404

@app.errorhandler(500)
def internal_error(error):
    logger.error("内部服务器错误", exc_info=True)
    return jsonify({"error": "内部服务器错误"}), 500

# 应用启动
if __name__ == '__main__':
    print("\n" + "="*60)
    print("🚀 智能知识图谱问答系统 v3.0 正在启动...")
    print(f"📊 Neo4j 连接: {config.NEO4J_URI}")
    print(f"🤖 AI 模型: {config.AI_MODEL} ({config.AI_PROVIDER})")
    print(f"💾 缓存方式: {'Redis' if cache_manager.cache_enabled else '内存'}")
    print(f"⚡ 线程池: {config.MAX_WORKERS} 个工作线程")
    print("\n🌐 服务运行在: http://127.0.0.1:5001")
    print("📋 API 端点:")
    print("  - POST /ai/nl2cypher        (优化的自然语言到 Cypher)")
    print("  - POST /ai/rag              (优化的 RAG，带流式传输)")
    print("  - GET  /ai/schema           (获取数据库模式)")
    print("  - POST /ai/debug/*         (调试端点)")
    print("  - GET  /admin/*            (管理端点)")
    print("  - GET  /health              (健康检查)")
    print("\n按 Ctrl+C 退出")
    print("="*60 + "\n")
    
    try:
        app.run(debug=False, port=5001, threaded=True)
        # app.run(host='0.0.0.0', debug=False, port=5001, threaded=True)
    except KeyboardInterrupt:
        print("\n正在关闭服务...")
        executor.shutdown(wait=True)
        driver.close()
        print("服务已安全关闭")
    except Exception as e:
        logger.error(f"应用启动失败: {e}")
        print(f"❌ 应用启动失败: {e}")
    finally:
        try:
            driver.close()
        except:
            pass