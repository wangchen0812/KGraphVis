<template>
  <div class="single-person-chat-container">
    <!-- 顶部工具栏 -->
    <div class="chat-header">
      <div class="chat-header-title">
        <h4 v-if="currentPersonName">与 {{ currentPersonName }} 对话</h4>
        <h4 v-else>请从人物列表中选择一位开始对话</h4>
      </div>
      <div class="header-right">
        <button @click="showPersonSelector = !showPersonSelector" class="btn-icon" title="选择新人物">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M12 5v14M5 12h14" />
          </svg>
        </button>
        <button @click="showPersonList = !showPersonList" class="btn-icon" title="对话列表">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M3 12h18M3 6h18M3 18h18" />
          </svg>
        </button>
        <button v-if="currentPersonName" @click="showDeleteConfirm = true" class="btn-icon" title="删除记录">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
          </svg>
        </button>
      </div>
    </div>

    <!-- 人物选择器侧边栏（选择新人物开启对话）-->
    <div v-if="showPersonSelector" class="person-selector-sidebar">
      <div class="sidebar-header">
        <h4>选择人物</h4>
        <button @click="showPersonSelector = false" class="btn-close">×</button>
      </div>
      
      <!-- 搜索框 -->
      <div class="search-box">
        <input 
          v-model="searchQuery" 
          type="text" 
          placeholder="搜索人物姓名或别名..." 
          class="search-input"
        />
      </div>
      
      <!-- 人物网格 -->
      <div class="persons-grid-container">
        <div v-if="loadingPersons" class="loading-state">
          <div class="spinner"></div>
          <p>加载中...</p>
        </div>
        <div v-else-if="filteredAvailablePersons.length === 0" class="empty-state">
          <p>未找到匹配的人物</p>
        </div>
        <div v-else class="persons-grid">
          <div 
            v-for="person in filteredAvailablePersons" 
            :key="person.name"
            @click="startNewChat(person)"
            class="person-card"
          >
            <img :src="getPersonAvatar(person.name, person.birth_place, person.birth_date)" class="person-card-avatar" @error="handleAvatarError" />
            <div class="person-card-name">{{ person.name }}</div>
            <div v-if="person.aliases && person.aliases.length > 0" class="person-card-alias">
              {{ Array.isArray(person.aliases) ? person.aliases[0] : person.aliases }}
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 对话列表侧边栏（已有对话）-->
    <div v-if="showPersonList" class="person-list-sidebar">
      <div class="sidebar-header">
        <h4>对话列表</h4>
        <button @click="showPersonList = false" class="btn-close">×</button>
      </div>
      <div class="person-list">
        <div
          v-for="(history, chatKey) in allChats"
          :key="chatKey"
          @click="switchPersonByChatKey(chatKey)"
          class="person-item"
          :class="{ active: chatKey === currentChatKey }"
        >
          <img :src="getPersonAvatarFromChatKey(chatKey)" class="person-avatar-small" @error="handleAvatarError" />
          <div class="person-info">
            <div class="person-name">{{ getPersonNameFromChatKey(chatKey) }}</div>
            <div class="last-message">{{ getLastMessage(history) }}</div>
          </div>
        </div>
        <div v-if="Object.keys(allChats).length === 0" class="no-chats">
          暂无对话记录
        </div>
      </div>
      <button @click="confirmDeleteAll" class="btn-delete-all">清空所有对话</button>
    </div>

    <!-- 删除确认对话框 -->
    <div v-if="showDeleteConfirm" class="modal-overlay" @click="showDeleteConfirm = false">
      <div class="modal-content" @click.stop>
        <h3>删除确认</h3>
        <p>确定要删除与 {{ currentPersonName }} 的聊天记录吗？</p>
        <div class="modal-actions">
          <button @click="showDeleteConfirm = false" class="btn-cancel">取消</button>
          <button @click="deleteCurrentChat" class="btn-confirm">确定</button>
        </div>
      </div>
    </div>

    <!-- 聊天消息区 -->
    <div class="chat-messages" ref="messagesContainer">
      <div v-if="!currentPersonName" class="welcome-prompt">
        <p>点击右上角加号按钮选择人物开始对话</p>
        <p>或点击列表按钮查看已有对话</p>
      </div>
      <template v-else>
        <div v-for="(msg, index) in currentChat" :key="index" class="message-wrapper" :class="msg.role">
          <img :src="msg.role === 'user' ? userAvatar : personAvatar" class="avatar" @error="handleAvatarError" />
          <div class="message-bubble">
            <div class="message-content" v-html="formatMessage(msg.content)"></div>
            <div class="message-time">{{ formatTime(msg.timestamp) }}</div>
          </div>
        </div>
        <div v-if="isLoading" class="message-wrapper assistant">
          <img :src="personAvatar" class="avatar" @error="handleAvatarError" />
          <div class="message-bubble loading">
            <div class="typing-indicator">
              <span></span><span></span><span></span>
            </div>
          </div>
        </div>
      </template>
    </div>

    <!-- 输入区 -->
    <div class="chat-input-area">
      <textarea
        v-model="userInput"
        @keydown.enter.exact.prevent="sendMessage"
        placeholder="输入您的问题..."
        rows="3"
        :disabled="isLoading || !currentPersonName"
      ></textarea>
      <button @click="sendMessage" :disabled="isLoading || !userInput.trim() || !currentPersonName" class="btn-send">
        <svg viewBox="0 0 24 24" fill="currentColor">
          <path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z" />
        </svg>
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, nextTick, onMounted } from 'vue';
import MarkdownIt from 'markdown-it';

const md = new MarkdownIt();

// 生成唯一聊天键（支持重名人物区分）
function getChatKey(personData) {
  if (!personData) return '';
  const { name, birth_place, birth_date } = personData;
  if (birth_place && birth_date) {
    return `${name}_${birth_place}_${birth_date}`;
  }
  return name;
}

// 状态管理
const currentPersonName = ref('');
const currentPersonData = ref(null); // 存储完整人物对象 {name, birth_place, birth_date}
const currentChatKey = ref('');
const allChats = ref({});
const userInput = ref('');
const isLoading = ref(false);
const showPersonList = ref(false);
const showPersonSelector = ref(false);
const showDeleteConfirm = ref(false);
const messagesContainer = ref(null);

// 人物选择器相关
const availablePersons = ref([]);
const loadingPersons = ref(false);
const searchQuery = ref('');
const props = defineProps({
excludedPersons: {
    type: Array,
    default: () => ['毛泽东', '周恩来', '朱德', '刘少奇', '邓小平', '李先念', '彭德怀', '陈毅', '贺龙', '刘伯承', '徐向前', '聂荣臻', '叶剑英', '罗荣桓', '李大钊', '瞿秋白', '方志敏', '叶挺', '项英', '博古', '张太雷', '恽代英', '夏明翰', '向警予', '任弼时', '董必武', '林彪', '王震', '陈赓', '粟裕', '黄克诚', '谭政', '萧劲光', '王树声', '陈锡联', '许世友', '杨勇', '杨得志', '韩先楚', '刘亚楼', '邓华', '陈再道', '王宏坤', '苏振华', '刘震', '陈士榘', '王建安', '李聚奎', '杨成武', '彭绍辉', '张云逸', '萧克', '王新亭', '傅钟', '傅秋涛', '王平', '吕正操', '洪学智', '周士第', '郭天民', '周纯全', '李涛', '李天佑', '杨至成', '陈伯钧', '钟期光', '唐亮', '韦国清', '乌兰夫', '张宗逊', '刘志丹', '左权', '彭雪枫', '罗炳辉', '杨靖宇', '赵尚志', '赵一曼', '江竹筠', '刘胡兰', '董存瑞', '黄继光', '邱少云', '杨根思', '罗盛教', '雷锋', '王进喜', '焦裕禄', '孔繁森', '钱学森', '邓稼先', '李四光', '华罗庚', '茅以升', '鲁迅', '郭沫若', '老舍', '巴金', '梅兰芳', '徐悲鸿', '齐白石', '冼星海', '聂耳', '蔡和森', '向忠发', '顾顺章', '张国焘', '高岗', '饶漱石', '林伯渠', '吴玉章', '徐特立', '谢觉哉', '续范亭', '李鼎铭']
  }
});


// 默认头像
const userAvatar = new URL('../assets/person/葛星彤头像.jpg', import.meta.url).href;
const defaultPersonAvatar = new URL('../assets/person/default.jpg', import.meta.url).href;
const personAvatar = computed(() => {
  if (!currentPersonData.value) return defaultPersonAvatar;
  return getPersonAvatar(
    currentPersonData.value.name,
    currentPersonData.value.birth_place,
    currentPersonData.value.birth_date
  );
});

// 本地存储键（与 PersonChat.vue 保持一致,实现记录互通）
const STORAGE_KEY = 'person_chat_history';

// 当前聊天记录（使用唯一键）
const currentChat = computed(() => {
  return allChats.value[currentChatKey.value] || [];
});

// 过滤可用人物列表
const filteredAvailablePersons = computed(() => {
  if (!searchQuery.value.trim()) return availablePersons.value.filter(person => !props.excludedPersons.includes(person.name));

  const query = searchQuery.value.toLowerCase();
  return availablePersons.value.filter(person => {
    const nameMatch = person.name.toLowerCase().includes(query);
    const aliasMatch = person.aliases && (
      Array.isArray(person.aliases) 
        ? person.aliases.some(alias => alias.toLowerCase().includes(query))
        : person.aliases.toLowerCase().includes(query)
    );
    return (nameMatch || aliasMatch) && !props.excludedPersons.includes(person.name);
  });
});

// 初始化
onMounted(() => {
  loadChatsFromStorage();
  loadAvailablePersons();
  startPollingForUpdates();
});

// 加载可选人物列表
// 加载可选人物列表（复用群聊的前端缓存，2小时）
async function loadAvailablePersons() {
  loadingPersons.value = true;
  try {
    const CACHE_KEY = 'group_chat_candidates_cache'; // 与 GroupChat.vue 共享缓存键
    const CACHE_DURATION = 2 * 60 * 60 * 1000; // 2小时（毫秒）

    // 1. 尝试从前端缓存读取
    const cachedData = localStorage.getItem(CACHE_KEY);
    if (cachedData) {
      try {
        const parsed = JSON.parse(cachedData);
        const cacheTime = parsed.timestamp || 0;
        const now = Date.now();

        // 检查缓存是否过期
        if (now - cacheTime < CACHE_DURATION) {
          console.log('✅ [单人对话] 从共享前端缓存加载候选人物列表');
          availablePersons.value = parsed.persons;
          loadingPersons.value = false;
          return;
        } else {
          console.log('⏰ [单人对话] 前端缓存已过期，重新请求');
          localStorage.removeItem(CACHE_KEY);
        }
      } catch (e) {
        console.warn('[单人对话] 解析缓存失败，清除缓存:', e);
        localStorage.removeItem(CACHE_KEY);
      }
    }

    // 2. 如果缓存无效，则从后端加载
    const response = await fetch('/api/persons/group-chat-candidates');
    const data = await response.json();
    availablePersons.value = data;

    // 3. 更新前端缓存
    localStorage.setItem(CACHE_KEY, JSON.stringify({
      timestamp: Date.now(),
      persons: data,
    }));
    console.log('✅ [单人对话] 已更新前端缓存');
  } catch (error) {
    console.error('[单人对话] 加载人物列表失败:', error);
  } finally {
    loadingPersons.value = false;
  }
}

// 开始与新人物对话
// 开始新对话（传入完整人物对象）
function startNewChat(person) {
  // person 可以是字符串（向后兼容）或对象 {name, birth_place, birth_date}
  let personName, personData;
  
  if (typeof person === 'string') {
    // 向后兼容：如果传入的是字符串，构造简单人物对象
    personName = person;
    personData = { name: person, birth_place: null, birth_date: null };
  } else {
    // 标准情况：传入完整人物对象
    personName = person.name;
    personData = person;
  }
  
  currentPersonName.value = personName;
  currentPersonData.value = personData;
  currentChatKey.value = getChatKey(personData);
  
  if (!allChats.value[currentChatKey.value]) {
    allChats.value[currentChatKey.value] = [];
  }
  showPersonSelector.value = false;
  searchQuery.value = '';
  nextTick(() => scrollToBottom());
}

// 保存聊天记录到 localStorage
function saveChatsToStorage() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(allChats.value));
  } catch (e) {
    console.error('保存聊天记录失败:', e);
  }
}

// 从 localStorage 加载聊天记录
function loadChatsFromStorage() {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored) {
      allChats.value = JSON.parse(stored);
    }
  } catch (e) {
    console.error('加载聊天记录失败:', e);
    allChats.value = {};
  }
}

// 发送消息
async function sendMessage() {
  if (!userInput.value.trim() || isLoading.value || !currentPersonName.value) return;

  const message = userInput.value.trim();
  userInput.value = '';

  // 添加用户消息
  const userMsg = {
    role: 'user',
    content: message,
    timestamp: new Date().toISOString()
  };

  if (!allChats.value[currentChatKey.value]) {
    allChats.value[currentChatKey.value] = [];
  }
  allChats.value[currentChatKey.value].push(userMsg);
  saveChatsToStorage();

  await nextTick();
  scrollToBottom();

  isLoading.value = true;
  let assistantMsg = null;
  
  try {
    const apiUrl = import.meta.env.VITE_API_URL;
    const response = await fetch(`${apiUrl}/ai/person_chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        person_data: currentPersonData.value, // 发送完整人物对象
        chat_history: allChats.value[currentChatKey.value],
        user_message: message
      })
    });

    if (!response.ok) {
      throw new Error(`HTTP错误: ${response.status}`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const events = buffer.split('\n\n');
      buffer = events.pop() || '';

      for (const event of events) {
        if (!event.trim()) continue;
        
        const lines = event.split('\n');
        let eventData = '';
        
        for (const line of lines) {
          if (line.startsWith('data: ')) {
            eventData = line.slice(6);
          }
        }
        
        if (eventData) {
          try {
            const data = JSON.parse(eventData);
            
            if (data.type === 'answer_chunk' && data.content) {
              if (!assistantMsg) {
                assistantMsg = {
                  role: 'assistant',
                  content: '',
                  timestamp: new Date().toISOString()
                };
                allChats.value[currentChatKey.value].push(assistantMsg);
              }
              
              assistantMsg.content += data.content;
              const currentKey = currentChatKey.value;
              allChats.value = {
                ...allChats.value,
                [currentKey]: [...allChats.value[currentKey]]
              };
              
              await nextTick();
              scrollToBottom();
            } else if (data.type === 'complete') {
              if (data.full_answer && assistantMsg) {
                assistantMsg.content = data.full_answer;
              }
              if (assistantMsg) saveChatsToStorage();
            } else if (data.type === 'error') {
              throw new Error(data.error);
            }
          } catch (e) {
            console.error('解析响应失败:', e);
          }
        }
      }
    }

    if (!assistantMsg || !assistantMsg.content.trim()) {
      if (assistantMsg) {
        allChats.value[currentChatKey.value].pop();
      }
      throw new Error('未收到有效回复');
    }
    
    saveChatsToStorage();

  } catch (error) {
    console.error('发送消息失败:', error);
    if (assistantMsg) {
      const lastMsg = allChats.value[currentChatKey.value]?.[allChats.value[currentChatKey.value].length - 1];
      if (lastMsg && lastMsg.role === 'assistant' && lastMsg === assistantMsg) {
        allChats.value[currentChatKey.value].pop();
      }
    }
    alert(`发送消息失败: ${error.message}`);
  } finally {
    isLoading.value = false;
    saveChatsToStorage();
    await nextTick();
    scrollToBottom();
  }
}

// 切换到其他人物
// 从 chatKey 中提取人物姓名
function getPersonNameFromChatKey(chatKey) {
  // chatKey 格式："name" 或 "name_birthplace_birthdate"
  return chatKey.split('_')[0];
}

// 从 chatKey 获取头像
function getPersonAvatarFromChatKey(chatKey) {
  // 尝试从 availablePersons 中查找完整人物信息
  const personName = getPersonNameFromChatKey(chatKey);
  const person = availablePersons.value.find(p => {
    const key = getChatKey(p);
    return key === chatKey;
  });
  
  if (person) {
    return getPersonAvatar(person.name, person.birth_place, person.birth_date);
  }
  
  // 如果找不到，使用基本姓名
  return getPersonAvatar(personName, null, null);
}

// 根据 chatKey 切换人物
function switchPersonByChatKey(chatKey) {
  const personName = getPersonNameFromChatKey(chatKey);
  
  // 从 availablePersons 查找完整人物对象
  const person = availablePersons.value.find(p => {
    const key = getChatKey(p);
    return key === chatKey;
  });
  
  if (person) {
    currentPersonName.value = person.name;
    currentPersonData.value = {
      name: person.name,
      birth_place: person.birth_place || null,
      birth_date: person.birth_date || null
    };
  } else {
    // 如果找不到，构造简单对象（向后兼容）
    currentPersonName.value = personName;
    currentPersonData.value = {
      name: personName,
      birth_place: null,
      birth_date: null
    };
  }
  
  currentChatKey.value = chatKey;
  showPersonList.value = false;
  nextTick(() => scrollToBottom());
}

// 切换人物（从已有对话列表）
// 删除当前聊天
function deleteCurrentChat() {
  delete allChats.value[currentChatKey.value];
  saveChatsToStorage();
  showDeleteConfirm.value = false;
  currentPersonName.value = '';
  currentPersonData.value = null;
  currentChatKey.value = '';
}

// 确认删除所有聊天
function confirmDeleteAll() {
  if (confirm('确定要删除所有对话记录吗？此操作不可恢复！')) {
    allChats.value = {};
    saveChatsToStorage();
    showPersonList.value = false;
    currentPersonName.value = '';
  }
}

// 获取人物头像
// 获取人物头像（支持重名人物）
// 参数：personName - 人物姓名, birthPlace - 出生地（可选）, birthDate - 出生日期（可选）
// 策略：
// 1. 如果有出生地和日期，先尝试精确匹配完整文件夹名
// 2. 如果精确匹配失败，尝试匹配以"姓名_"开头的文件夹（模糊匹配重名人物）
// 3. 最后降级到纯姓名文件夹
function getPersonAvatar(personName, birthPlace = null, birthDate = null) {
  const imageModules = import.meta.glob('../assets/person/images/**/*', { eager: true, as: 'url' });
  
  // 如果提供了出生地和出生日期，优先尝试精确匹配
  if (birthPlace && birthDate) {
    // 1. 尝试精确匹配完整文件夹名
    const exactFolderName = `${personName}_${birthPlace}_${birthDate}`;
    let images = Object.keys(imageModules)
      .filter(path => path.includes(`/images/${exactFolderName}/`))
      .sort()
      .map(path => imageModules[path]);
    
    if (images.length > 0) {
      return images[0];
    }
    
    // 2. 精确匹配失败，尝试模糊匹配以"姓名_"开头的文件夹
    // 这可以处理文件夹名称格式差异（如地址格式不同）
    images = Object.keys(imageModules)
      .filter(path => {
        const match = path.match(/\/images\/([^\/]+)\//); 
        if (!match) return false;
        const folderName = match[1];
        // 匹配以"姓名_"开头且包含出生日期的文件夹
        return folderName.startsWith(`${personName}_`) && folderName.includes(birthDate);
      })
      .sort()
      .map(path => imageModules[path]);
    
    if (images.length > 0) {
      return images[0];
    }
  }
  
  // 3. 降级到普通姓名格式（精确匹配）
  const images = Object.keys(imageModules)
    .filter(path => {
      const match = path.match(/\/images\/([^\/]+)\//); 
      if (!match) return false;
      const folderName = match[1];
      return folderName === personName;
    })
    .sort()
    .map(path => imageModules[path]);
  
  return images.length > 0 ? images[0] : defaultPersonAvatar;
}

// 头像加载失败处理
function handleAvatarError(event) {
  event.target.src = defaultPersonAvatar;
}

// 获取最后一条消息
function getLastMessage(history) {
  if (!history || history.length === 0) return '暂无消息';
  const lastMsg = history[history.length - 1];
  const content = lastMsg.content.substring(0, 30);
  return content.length < lastMsg.content.length ? content + '...' : content;
}

// 格式化消息
function formatMessage(content) {
  try {
    return md.render(content);
  } catch (e) {
    return content.replace(/\n/g, '<br>');
  }
}

// 格式化时间
function formatTime(timestamp) {
  const date = new Date(timestamp);
  const now = new Date();
  const diff = now - date;
  
  if (diff < 60000) return '刚刚';
  if (diff < 3600000) return `${Math.floor(diff / 60000)}分钟前`;
  if (diff < 86400000) return `${Math.floor(diff / 3600000)}小时前`;
  
  return date.toLocaleString('zh-CN', {
    month: 'numeric',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  });
}

// 滚动到底部
function scrollToBottom() {
  if (messagesContainer.value) {
    messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight;
  }
}

// 定时轮询后端数据更新
function startPollingForUpdates() {
  const POLLING_INTERVAL = 1 * 60 * 60 * 1000; // 每1h轮询一次
  const CACHE_KEY = 'group_chat_candidates_cache';

  setInterval(async () => {
    try {
      const response = await fetch('/api/persons');
      const data = await response.json();

      // 检查是否有新数据（通过时间戳或数据内容）
      const cachedData = sessionStorage.getItem(CACHE_KEY);
      if (cachedData) {
        const parsedCache = JSON.parse(cachedData);
        if (JSON.stringify(parsedCache.persons) !== JSON.stringify(data)) {
          console.log('检测到后端数据更新，刷新 sessionStorage');
          refreshCandidatesFromBackendSession();
        }
      } else {
        console.log('无缓存数据，初始化 sessionStorage');
        refreshCandidatesFromBackendSession();
      }
    } catch (error) {
      console.error('轮询后端数据更新失败:', error);
    }
  }, POLLING_INTERVAL);
}
</script>

<style scoped>
.single-person-chat-container {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: var(--bg-secondary);
  position: relative;
}

.chat-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 16px;
  background: var(--bg-primary);
  border-bottom: 1px solid var(--border-color);
}

.chat-header-title {
  flex: 1;
  text-align: center;
}

.chat-header-title h4 {
  margin: 0;
  font-size: 1em;
  color: var(--text-primary);
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.btn-icon {
  background: transparent;
  border: none;
  cursor: pointer;
  padding: 6px;
  border-radius: 4px;
  color: var(--text-secondary);
  transition: all 0.2s;
  display: flex;
  align-items: center;
  justify-content: center;
}

.btn-icon svg {
  width: 20px;
  height: 20px;
}

.btn-icon:hover {
  background: var(--bg-hover);
  color: var(--accent-color);
}

/* 人物选择器侧边栏 */
.person-selector-sidebar {
  position: absolute;
  top: 0;
  right: 0;
  width: 400px;
  height: 100%;
  background: var(--bg-primary);
  border-left: 1px solid var(--border-color);
  z-index: 15;
  display: flex;
  flex-direction: column;
  box-shadow: -2px 0 8px rgba(0, 0, 0, 0.1);
}

.search-box {
  padding: 12px 16px;
  border-bottom: 1px solid var(--border-color);
}

.search-input {
  width: 100%;
  padding: 8px 12px;
  border: 1px solid var(--border-color);
  border-radius: 6px;
  background: var(--bg-secondary);
  color: var(--text-primary);
  font-size: 0.9em;
}

.search-input:focus {
  outline: none;
  border-color: var(--accent-color);
}

.persons-grid-container {
  flex: 1;
  overflow-y: auto;
  padding: 12px;
}

.loading-state, .empty-state {
  text-align: center;
  padding: 60px 20px;
  color: var(--text-muted);
}

.spinner {
  width: 40px;
  height: 40px;
  border: 4px solid var(--border-color);
  border-top-color: var(--accent-color);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
  margin: 0 auto 16px;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.persons-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(100px, 1fr));
  gap: 12px;
}

.person-card {
  padding: 12px 8px;
  background: var(--bg-secondary);
  border: 2px solid var(--border-color);
  border-radius: 8px;
  text-align: center;
  cursor: pointer;
  transition: all 0.2s;
}

.person-card:hover {
  border-color: var(--accent-color);
  transform: translateY(-2px);
  box-shadow: 0 4px 8px rgba(0, 0, 0, 0.1);
}

.person-card-avatar {
  width: 60px;
  height: 60px;
  border-radius: 50%;
  object-fit: cover;
  margin: 0 auto 8px;
  display: block;
}

.person-card-name {
  font-weight: 600;
  font-size: 0.85em;
  margin-bottom: 4px;
  color: var(--text-primary);
}

.person-card-alias {
  font-size: 0.75em;
  color: var(--text-muted);
}

/* 对话列表侧边栏 */
.person-list-sidebar {
  position: absolute;
  top: 0;
  right: 0;
  width: 280px;
  height: 100%;
  background: var(--bg-primary);
  border-left: 1px solid var(--border-color);
  z-index: 10;
  display: flex;
  flex-direction: column;
  box-shadow: -2px 0 8px rgba(0, 0, 0, 0.1);
}

.sidebar-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 16px;
  border-bottom: 1px solid var(--border-color);
}

.sidebar-header h4 {
  margin: 0;
  font-size: 1em;
  color: var(--text-primary);
}

.btn-close {
  background: transparent;
  border: none;
  font-size: 24px;
  cursor: pointer;
  color: var(--text-secondary);
  padding: 0;
  width: 24px;
  height: 24px;
}

.btn-close:hover {
  color: var(--text-primary);
}

.person-list {
  flex: 1;
  overflow-y: auto;
  padding: 8px;
}

.person-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s;
  margin-bottom: 4px;
}

.person-item:hover {
  background: var(--bg-hover);
}

.person-item.active {
  background: var(--accent-color);
  color: white;
}

.person-avatar-small {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  object-fit: cover;
}

.person-info {
  flex: 1;
  min-width: 0;
}

.person-name {
  font-weight: 600;
  font-size: 0.95em;
  margin-bottom: 4px;
}

.last-message {
  font-size: 0.85em;
  color: var(--text-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.person-item.active .last-message {
  color: rgba(255, 255, 255, 0.8);
}

.no-chats {
  text-align: center;
  padding: 40px 20px;
  color: var(--text-muted);
  font-size: 0.9em;
}

.btn-delete-all {
  margin: 16px;
  padding: 10px;
  background: #ff4444;
  color: white;
  border: none;
  border-radius: 6px;
  cursor: pointer;
  font-size: 0.9em;
  transition: all 0.2s;
}

.btn-delete-all:hover {
  background: #cc0000;
}

.modal-overlay {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 20;
}

.modal-content {
  background: var(--bg-primary);
  padding: 24px;
  border-radius: 8px;
  max-width: 400px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
}

.modal-content h3 {
  margin: 0 0 12px 0;
  color: var(--text-primary);
}

.modal-content p {
  margin: 0 0 20px 0;
  color: var(--text-secondary);
}

.modal-actions {
  display: flex;
  gap: 12px;
  justify-content: flex-end;
}

.btn-cancel, .btn-confirm {
  padding: 8px 16px;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-size: 0.9em;
  transition: all 0.2s;
}

.btn-cancel {
  background: var(--bg-secondary);
  color: var(--text-primary);
}

.btn-cancel:hover {
  background: var(--bg-hover);
}

.btn-confirm {
  background: #ff4444;
  color: white;
}

.btn-confirm:hover {
  background: #cc0000;
}

.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.welcome-prompt {
  text-align: center;
  padding: 60px 20px;
  color: var(--text-muted);
}

.welcome-prompt p {
  margin: 8px 0;
  font-size: 1em;
}

.message-wrapper {
  display: flex;
  gap: 12px;
  max-width: 85%;
}

.message-wrapper.user {
  align-self: flex-end;
  flex-direction: row-reverse;
}

.message-wrapper.assistant {
  align-self: flex-start;
}

.avatar {
  width: 60px;
  height: 60px;
  border-radius: 50%;
  object-fit: cover;
  flex-shrink: 0;
}

.message-bubble {
  background: var(--bg-primary);
  padding: 10px 14px;
  border-radius: 12px;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.1);
}

.message-wrapper.user .message-bubble {
  background: var(--accent-color);
  color: white;
}

.message-content {
  font-size: 0.95em;
  line-height: 1.5;
  word-wrap: break-word;
}

.message-wrapper.user .message-content {
  color: white;
}

.message-time {
  font-size: 0.75em;
  color: var(--text-muted);
  margin-top: 6px;
  text-align: right;
}

.message-wrapper.user .message-time {
  color: rgba(255, 255, 255, 0.7);
}

.message-bubble.loading {
  padding: 14px 20px;
}

.typing-indicator {
  display: flex;
  gap: 4px;
}

.typing-indicator span {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--accent-color);
  animation: typing 1.4s infinite;
}

.typing-indicator span:nth-child(2) {
  animation-delay: 0.2s;
}

.typing-indicator span:nth-child(3) {
  animation-delay: 0.4s;
}

@keyframes typing {
  0%, 60%, 100% {
    transform: translateY(0);
  }
  30% {
    transform: translateY(-10px);
  }
}

.chat-input-area {
  display: flex;
  gap: 12px;
  padding: 16px;
  background: var(--bg-primary);
  border-top: 1px solid var(--border-color);
}

.chat-input-area textarea {
  flex: 1;
  padding: 10px 14px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: var(--bg-secondary);
  color: var(--text-primary);
  font-size: 0.95em;
  resize: none;
  font-family: inherit;
}

.chat-input-area textarea:focus {
  outline: none;
  border-color: var(--accent-color);
}

.chat-input-area textarea:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.btn-send {
  padding: 10px 16px;
  background: var(--accent-color);
  color: white;
  border: none;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 50px;
}

.btn-send:hover:not(:disabled) {
  background: var(--accent-hover);
  transform: translateY(-1px);
}

.btn-send:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.btn-send svg {
  width: 20px;
  height: 20px;
}

.message-content :deep(p) {
  margin: 0 0 8px 0;
}

.message-content :deep(p:last-child) {
  margin-bottom: 0;
}

.message-content :deep(code) {
  background: rgba(0, 0, 0, 0.1);
  padding: 2px 6px;
  border-radius: 3px;
  font-family: monospace;
  font-size: 0.9em;
}

.message-wrapper.user .message-content :deep(code) {
  background: rgba(255, 255, 255, 0.2);
}

.chat-messages::-webkit-scrollbar,
.person-list::-webkit-scrollbar {
  width: 6px;
}

.chat-messages::-webkit-scrollbar-track,
.person-list::-webkit-scrollbar-track {
  background: transparent;
}

.chat-messages::-webkit-scrollbar-thumb,
.person-list::-webkit-scrollbar-thumb {
  background: var(--border-color);
  border-radius: 3px;
}

.chat-messages::-webkit-scrollbar-thumb:hover,
.person-list::-webkit-scrollbar-thumb:hover,
.persons-grid-container::-webkit-scrollbar-thumb:hover {
  background: var(--text-muted);
}

.persons-grid-container::-webkit-scrollbar {
  width: 6px;
}

.persons-grid-container::-webkit-scrollbar-track {
  background: transparent;
}

.persons-grid-container::-webkit-scrollbar-thumb {
  background: var(--border-color);
  border-radius: 3px;
}
</style>
