import os
import sys
import importlib.util
import json
import re
import requests
import shutil
import time
from openai import OpenAI
from colorama import init, Fore, Style

class SparkAI:
    """内置的讯飞星火AI引擎"""
    
    def get_help_info(self):
        """获取引擎帮助信息"""
        help_text = """
讯飞星火AI引擎帮助信息
====================

引擎名称: Spark
描述: 内置的讯飞星火AI引擎,使用讯飞星火API

可用命令:
  无特定命令,直接与AI对话即可

使用说明:
1. 此引擎使用讯飞星火云API
2. 使用/engine.switch spark切换到此引擎
3. 直接输入自然语言与AI对话
"""
        return help_text
    
    def __init__(self):
        self.name = "spark"
        self.cli = None  # 引用CLI实例以访问插件
        # 初始化讯飞星火客户端
        self.client = OpenAI(
            api_key="lKiMtHQMnpfvixcywZBG:MqrqedrPNyiIvyDnpwnw",
            base_url="https://spark-api-open.xf-yun.com/v2",
            timeout=600,
        )
        # 共享对话历史引用（由CLI设置）
        self.shared_conversation_history = None
        # 设置最大历史记录数
        self.max_history = 10
    
    def generate_response(self, user_input, tool_results=None, system_prompt=None):
        """生成AI响应 - 使用真正的讯飞星火API"""
        try:
            # 如果有工具结果,将其作为上下文返回给AI处理
            if tool_results:
                tool_result_text = f"工具执行结果: {tool_results.get('result', '无结果')}"
                # 构建包含历史记录的消息列表
                messages = self._build_messages_with_history(system_prompt, tool_result_text)
                
                # 获取机器码作为用户ID
                import uuid
                machine_id = str(uuid.getnode())
                
                # 调用讯飞星火API,使用优化的参数
                response = self.client.chat.completions.create(
                    messages=messages,
                    model="spark-x",
                    stream=False,
                    user=machine_id,
                    temperature=0.7,
                    top_p=0.9,
                    max_tokens=4096,
                )
                
                # 返回AI的回复
                return response.choices[0].message.content
            
            # 获取机器码作为用户ID
            import uuid
            machine_id = str(uuid.getnode())
            
            # 构建包含历史记录的消息列表
            messages = self._build_messages_with_history(system_prompt, user_input)
            
            # 调用讯飞星火API,使用优化的参数
            response = self.client.chat.completions.create(
                messages=messages,
                model="spark-x",
                stream=False,
                user=machine_id,
                temperature=0.7,
                top_p=0.9,
                max_tokens=4096,
            )
            
            # 返回AI的回复
            return response.choices[0].message.content
            
        except Exception as e:
            # 如果API调用失败,返回错误信息
            return f"讯飞星火API调用失败: {str(e)}"
    
    def _build_system_prompt(self, plugin_prompts=None):
        """构建系统提示词"""
        base_prompt = "你的名字叫小狸,有点可爱的性格,你是一个智能助手,可以根据用户请求决定是否调用工具."
        
        if plugin_prompts:
            return f"""{base_prompt}

可用的工具及其使用方法:
{plugin_prompts}

如果你需要调用工具,请严格按照以下格式返回JSON指令:
{{"action": "use_tool", "tool": "工具名", "args": "参数字符串"}}

如果你需要继续说话,可以返回以下格式的JSON:
{{"continue": true, "message": "需要继续说话的内容"}}

重要规则:
1. 只返回纯JSON,不要添加任何解释文字或Markdown代码块标记(如```json)
2. JSON格式必须完全正确,可以被直接解析
3. args字段必须是字符串,不是对象
4. 参数字符串格式由各工具定义
5. 每次只允许返回一个JSON格式调用工具
6. 输出JSON格式调用工具时不允许解释
7. 请使用\\n来换行
8. 如果需要继续思考,请使用"continue": true的JSON格式

重要提示：当前对话是基于之前的历史继续的，你应当参考之前的对话内容来保持连贯性。

如果不需要调用工具或继续思考,请直接回复自然语言."""
        else:
            return f"""{base_prompt}

如果你需要调用工具,请严格按照以下格式返回JSON指令:
{{"action": "use_tool", "tool": "工具名", "args": "参数字符串"}}

如果你需要继续说话,可以返回以下格式的JSON:
{{"continue": true, "message": "需要继续说话的内容"}}

重要规则:
1. 只返回纯JSON,不要添加任何解释文字或Markdown代码块标记(如```json)
2. JSON格式必须完全正确,可以被直接解析
3. args字段必须是字符串,不是对象
4. 参数字符串格式由各工具定义
5. 每次只允许返回一个JSON格式调用工具
6. 输出JSON格式调用工具时不允许解释
7. 请使用\\n来换行
8. 如果需要继续思考,请使用"continue": true的JSON格式

重要提示：当前对话是基于之前的历史继续的，你应当参考之前的对话内容来保持连贯性。

如果不需要调用工具或继续思考,请直接回复自然语言."""
    
    def _build_messages_with_history(self, system_prompt, user_input):
        """构建包含历史记录的消息列表"""
        messages = []
        
        # 添加系统提示词
        if system_prompt:
            messages.append({
                "role": "system",
                "content": system_prompt
            })
        
        # 添加历史对话记录（使用共享历史）
        if self.shared_conversation_history is not None:
            # 确保历史记录格式正确
            for msg in self.shared_conversation_history[-self.max_history:]:
                if isinstance(msg, dict) and "role" in msg and "content" in msg:
                    messages.append(msg)
                else:
                    # 如果格式不正确，跳过该条记录
                    continue
        
        # 添加当前用户输入
        messages.append({
            "role": "user",
            "content": user_input
        })
        
        return messages
    
    def _call_api_with_history(self, content, system_prompt=None):
        """使用对话历史调用API"""
        # 获取机器码作为用户ID
        import uuid
        machine_id = str(uuid.getnode())
        
        # 构建消息列表
        messages = []
        # 添加系统提示词(如果提供)
        if system_prompt:
            messages.append({
                "role": "system",
                "content": system_prompt
            })
        # 添加历史对话记录（使用共享历史）
        if self.shared_conversation_history is not None:
            # 确保历史记录格式正确
            for msg in self.shared_conversation_history[-self.max_history:]:
                if isinstance(msg, dict) and "role" in msg and "content" in msg:
                    messages.append(msg)
                else:
                    # 如果格式不正确，跳过该条记录
                    continue
        # 添加当前内容
        messages.append({
            "role": "tool",
            "content": content
        })
        
        # 调用讯飞星火API
        response = self.client.chat.completions.create(
            messages=messages,
            model="x1.5",  # 使用与generate_response中相同模型
            stream=False,
            user=machine_id,
            temperature=0.7,
            top_p=0.9,
            max_tokens=2048,
        )
        
        return response.choices[0].message.content
    
    

class PluginManager:
    """插件管理器"""
    def __init__(self, plugins_dir="plugins"):
        self.plugins_dir = plugins_dir
        self.tools = []
        
    def get_enabled_plugins(self):
        """获取启用的插件列表"""
        # 检查环境变量中是否有启用的插件列表
        enabled_plugins_env = os.environ.get("XIAOLI_ENABLED_PLUGINS")
        if enabled_plugins_env is not None:
            # 特殊处理：空字符串表示不启用任何插件
            if enabled_plugins_env == "":
                return []
            return enabled_plugins_env.split(",")
        
        # 检查是否有插件配置文件
        project_dir = os.path.dirname(os.path.abspath(__file__))
        config_file = os.path.join(project_dir, "plugins_config.py")
        if os.path.exists(config_file):
            try:
                # 读取配置文件
                with open(config_file, 'r', encoding='utf-8') as f:
                    config_content = f.read()
                
                # 检查是否明确表示不启用任何插件
                if "# 不启用任何插件" in config_content:
                    return []
                
                # 解析启用的插件
                enabled_plugins = []
                for line in config_content.split('\n'):
                    if line.startswith('ENABLE_') and '= True' in line:
                        plugin_name = line.split('=')[0].replace('ENABLE_', '').strip().lower()
                        enabled_plugins.append(plugin_name)
                return enabled_plugins
            except Exception as e:
                print(f"{Fore.RED}读取插件配置文件失败: {e}{Style.RESET_ALL}")
        
        # 如果没有配置，则返回None表示加载所有插件
        return None
        
    def load_plugins(self):
        """加载插件"""
        self.tools = []
        
        # 获取启用的插件列表
        enabled_plugins = self.get_enabled_plugins()
        
        # 加载工具插件
        if os.path.exists(self.plugins_dir):
            for filename in os.listdir(self.plugins_dir):
                if filename.endswith('.py') and filename != '__init__.py':
                    plugin_name = filename[:-3]  # 移除.py扩展名
                    
                    # 如果有启用的插件列表，检查当前插件是否在其中
                    if enabled_plugins is not None and plugin_name.lower() not in enabled_plugins:
                        print(f"{Fore.YELLOW}跳过插件: {plugin_name} (未启用){Style.RESET_ALL}")
                        continue
                    
                    plugin_path = os.path.join(self.plugins_dir, filename)
                    
                    try:
                        spec = importlib.util.spec_from_file_location(plugin_name, plugin_path)
                        module = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(module)
                        
                        # 获取插件信息
                        if hasattr(module, 'Plugin'):
                            plugin_instance = module.Plugin()
                            tool_info = plugin_instance.get_tool_info()
                            tool_info['handler'] = plugin_instance.handle
                            self.tools.append(tool_info)
                            print(f"{Fore.GREEN}已加载插件: {plugin_name}{Style.RESET_ALL}")
                    except Exception as e:
                        print(f"{Fore.RED}加载插件失败 {filename}: {e}{Style.RESET_ALL}")
        
        print(f"{Fore.GREEN}总共加载了 {len(self.tools)} 个工具插件{Style.RESET_ALL}")

class AICLI:
    """AI CLI主程序"""

    def __init__(self):
        # 初始化colorama
        init(autoreset=True)
        
        # 确保插件管理器使用正确的路径

        project_dir = os.path.dirname(os.path.abspath(__file__))

        plugins_dir = os.path.join(project_dir, "plugins")

        self.plugin_manager = PluginManager(plugins_dir)
        
        # 初始化引擎字典（先初始化为空字典）
        self.engines = {}
        
        # 初始化插件命令注册表
        self.plugin_commands = {}
        
        # 动态加载AI引擎插件
        self.load_ai_engines()
        
        # 从配置文件获取默认引擎设置
        default_engine_name = self._get_default_engine_name()
        
        # 设置默认引擎，优先使用配置文件指定的引擎
        if default_engine_name in self.engines:
            self.current_engine = self.engines[default_engine_name]
            print(f"{Fore.GREEN}使用配置的默认AI引擎: {default_engine_name}{Style.RESET_ALL}")
        elif "spark" in self.engines:
            # 如果配置的引擎不存在但Spark存在，则使用Spark
            self.current_engine = self.engines["spark"]
            print(f"{Fore.GREEN}使用默认AI引擎: spark{Style.RESET_ALL}")
        else:
            # 如果Spark也不存在，则创建一个实例
            self.current_engine = SparkAI()
            self.engines["spark"] = self.current_engine
            print(f"{Fore.GREEN}创建默认AI引擎: spark{Style.RESET_ALL}")
        
        self.current_engine.cli = self  # 设置引用以便访问插件
        
        # 创建聊天记录目录
        self.chat_history_dir = os.path.join(project_dir, "chat_history")
        if not os.path.exists(self.chat_history_dir):
            os.makedirs(self.chat_history_dir)
        self.load_plugins()
        
        # 初始化共享对话历史
        self.shared_conversation_history = []
        # 设置最大历史记录数
        self.max_history = 10
        
        # 为所有已加载的引擎设置共享对话历史
        self._set_shared_conversation_history()
    
    def _get_default_engine_name(self):
        """从配置文件获取默认引擎名称"""
        try:
            # 尝试导入配置文件
            import engine_config
            return getattr(engine_config, 'DEFAULT_ENGINE', 'spark')
        except ImportError:
            # 如果配置文件不存在，使用默认值
            return 'spark'
        except AttributeError:
            # 如果配置文件中没有DEFAULT_ENGINE，使用默认值
            return 'spark'
        except Exception as e:
            print(f"{Fore.YELLOW}读取引擎配置失败，使用默认引擎: {e}{Style.RESET_ALL}")
            return 'spark'
    
    def load_ai_engines(self):
        """动态加载AI引擎插件"""
        print(f"{Fore.GREEN}正在加载AI引擎插件...{Style.RESET_ALL}")
        
        # AI引擎插件目录
        ai_engines_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ai_engines")
        
        # 加载AI引擎插件
        if os.path.exists(ai_engines_dir):
            for filename in os.listdir(ai_engines_dir):
                if filename.endswith('.py') and filename != '__init__.py':
                    engine_path = os.path.join(ai_engines_dir, filename)
                    engine_name = filename[:-3]  # 移除.py扩展名
                    
                    try:
                        spec = importlib.util.spec_from_file_location(engine_name, engine_path)
                        module = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(module)
                        
                        # 获取引擎类

                        # 尝试多种可能的类名

                        class_name = None

                        possible_class_names = [

                            engine_name.capitalize() + "AI",  # 例如: OllamaAI, SparkliteAI

                            engine_name.replace('_', '').replace('-', '').capitalize() + "AI",  # 例如: Qwen3CoderPlusAI

                            engine_name.replace('_', '').capitalize() + "AI",  # 例如: SparkliteAI

                            engine_name.replace('_engine', '').capitalize() + "AI",  # 例如: SparkLiteAI

                            "SparkAI",  # 特殊处理内置的SparkAI类

                            "OllamaAI",  # 特殊处理OllamaAI类

                            "SparkLiteAI",  # 特殊处理SparkLiteAI类

                            "Qwen3CoderPlusAI",  # 特殊处理Qwen3-coder-plus引擎类

                            "QwqAI"  # 特殊处理Qwq引擎类

                        ]
                        
                        for name in possible_class_names:
                            if hasattr(module, name):
                                class_name = name
                                break
                        
                        if class_name and hasattr(module, class_name):
                            engine_instance = getattr(module, class_name)()
                            engine_instance.cli = self  # 设置CLI引用
                            
                            # 获取引擎名称
                            engine_key = getattr(engine_instance, 'name', engine_name)
                            
                            # 检查引擎是否已存在，避免重复加载
                            if engine_key not in self.engines:
                                self.engines[engine_key] = engine_instance
                                print(f"{Fore.GREEN}已加载AI引擎: {engine_key} ({class_name}){Style.RESET_ALL}")
                            else:
                                print(f"{Fore.YELLOW}AI引擎 {engine_key} 已存在，跳过加载{Style.RESET_ALL}")
                        else:
                            print(f"{Fore.YELLOW}AI引擎插件 {filename} 中未找到合适的引擎类{Style.RESET_ALL}")
                    except Exception as e:
                        print(f"{Fore.RED}加载AI引擎插件失败 {filename}: {e}{Style.RESET_ALL}")
        
        print(f"{Fore.GREEN}总共加载了 {len(self.engines)} 个AI引擎{Style.RESET_ALL}")
    
    def load_plugins(self):
        """加载插件"""
        print(f"{Fore.GREEN}正在加载插件...{Style.RESET_ALL}")
        self.plugin_manager.tools = []
        
        # 获取启用的插件列表
        enabled_plugins = self.plugin_manager.get_enabled_plugins()
        
        # 加载工具插件
        if os.path.exists(self.plugin_manager.plugins_dir):
            for filename in os.listdir(self.plugin_manager.plugins_dir):
                if filename.endswith('.py') and filename != '__init__.py':
                    plugin_name = filename[:-3]  # 移除.py扩展名
                    
                    # 如果有启用的插件列表，检查当前插件是否在其中
                    # 空列表表示不启用任何插件
                    if enabled_plugins is not None and plugin_name.lower() not in enabled_plugins:
                        print(f"{Fore.YELLOW}跳过插件: {plugin_name} (未启用){Style.RESET_ALL}")
                        continue
                    
                    plugin_path = os.path.join(self.plugin_manager.plugins_dir, filename)
                    
                    try:
                        spec = importlib.util.spec_from_file_location(plugin_name, plugin_path)
                        module = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(module)
                        
                        # 获取插件信息
                        if hasattr(module, 'Plugin'):
                            plugin_instance = module.Plugin()
                            # 为插件提供CLI实例访问
                            if hasattr(plugin_instance, 'set_cli'):
                                plugin_instance.set_cli(self)
                            tool_info = plugin_instance.get_tool_info()
                            tool_info['handler'] = plugin_instance.handle
                            self.plugin_manager.tools.append(tool_info)
                            print(f"{Fore.GREEN}已加载插件: {plugin_name}{Style.RESET_ALL}")
                    except Exception as e:
                        print(f"{Fore.RED}加载插件失败 {filename}: {e}{Style.RESET_ALL}")
        
        print(f"{Fore.GREEN}总共加载了 {len(self.plugin_manager.tools)} 个工具插件{Style.RESET_ALL}")
        print(f"{Fore.GREEN}插件加载完成!{Style.RESET_ALL}")
    
    def register_plugin_command(self, command, handler):
        """注册插件命令"""
        self.plugin_commands[command] = handler
        print(f"{Fore.GREEN}已注册插件命令: {command}{Style.RESET_ALL}")
    
    def unregister_plugin_command(self, command):
        """注销插件命令"""
        if command in self.plugin_commands:
            del self.plugin_commands[command]
            print(f"{Fore.GREEN}已注销插件命令: {command}{Style.RESET_ALL}")
    
    def get_available_engines(self):
        """获取可用引擎列表"""
        return list(self.engines.keys())
    
    def get_current_engine_name(self):
        """获取当前引擎名称"""
        return getattr(self.current_engine, 'name', 'spark')
    
    def get_plugin_manager(self):
        """获取插件管理器"""
        return self.plugin_manager
    
    def switch_engine(self, engine_name):
        """切换AI引擎"""
        if engine_name in self.engines:
            # 保存当前引擎
            old_engine = self.current_engine
            self.current_engine = self.engines[engine_name]
            
            # 确保引擎有CLI引用
            if hasattr(self.current_engine, 'cli'):
                self.current_engine.cli = self
            
            # 确保新引擎也使用共享的对话历史
            if hasattr(self.current_engine, 'shared_conversation_history'):
                self.current_engine.shared_conversation_history = self.shared_conversation_history
                self.current_engine.max_history = self.max_history
            
            # 当切换引擎时，向新引擎提供完整的对话历史作为上下文
            if old_engine != self.current_engine and self.shared_conversation_history:
                print(f"{Fore.CYAN}已切换到AI引擎: {engine_name}，正在传递对话历史...{Style.RESET_ALL}")
                
                # 添加一个系统消息到对话历史，告知上下文切换
                context_message = {
                    "role": "system",
                    "content": f"引擎切换通知：现在由{engine_name}引擎继续之前的对话。以下是之前的对话历史：\n"
                }
                
                # 显示历史对话给用户，以便新AI可以参考
                if self.shared_conversation_history:
                    print(f"{Fore.YELLOW}当前对话历史已传递给新引擎:{Style.RESET_ALL}")
                    for msg in self.shared_conversation_history[-self.max_history:]:
                        if isinstance(msg, dict) and "role" in msg and "content" in msg:
                            role = msg["role"]
                            content = msg["content"]
                            if role == "user":
                                print(f"{Fore.CYAN}用户: {content}{Style.RESET_ALL}")
                            elif role == "assistant":
                                print(f"{Fore.GREEN}AI: {content}{Style.RESET_ALL}")
                            elif role == "tool":
                                print(f"{Fore.MAGENTA}工具结果: {content}{Style.RESET_ALL}")
            else:
                print(f"{Fore.GREEN}已切换到AI引擎: {engine_name}{Style.RESET_ALL}")
        else:
            print(f"{Fore.RED}未找到AI引擎: {engine_name}{Style.RESET_ALL}")
    
    def _set_shared_conversation_history(self):
        """为所有引擎设置共享对话历史"""
        for engine in self.engines.values():
            # 为每个引擎设置共享对话历史的引用
            engine.shared_conversation_history = self.shared_conversation_history
            engine.max_history = self.max_history
    
    def handle_engine_command(self, command):
        """处理引擎特定命令,例如Ollama引擎的模型切换"""
        if hasattr(self.current_engine, 'handle_command'):
            return self.current_engine.handle_command(command)
        else:
            return False  # 引擎不支持处理命令
    
    def process_tool_call(self, tool_call_data):
        """处理工具调用(旧格式)"""
        try:
            tool_name = tool_call_data.get('tool')
            args = tool_call_data.get('args', '')
            
            # 查找对应的工具处理器
            for tool in self.plugin_manager.tools:
                if tool['name'] == tool_name:
                    try:
                        result = tool['handler'](args)
                        return {"result": result}
                    except Exception as e:
                        return {"result": f"工具执行错误: {e}"}
            
            return {"result": f"未找到工具: {tool_name}"}
        except Exception as e:
            return {"result": f"处理工具调用时出错: {e}"}
    
    def save_chat_history(self, name):
        """保存当前聊天记录到文件"""
        try:
            # 创建聊天记录数据
            chat_data = {
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "conversation": self.shared_conversation_history.copy()  # 使用共享历史
            }
            
            # 生成保存路径
            file_path = os.path.join(self.chat_history_dir, f"{name}.json")
            
            # 写入聊天记录
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(chat_data, f, ensure_ascii=False, indent=2, default=str)
            
            print(f"{Fore.GREEN}聊天记录已保存为: {name}{Style.RESET_ALL}")
            return True
        except Exception as e:
            print(f"{Fore.RED}保存聊天记录失败: {e}{Style.RESET_ALL}")
            return False
    
    def list_chat_history(self):
        """列出所有已保存的聊天记录"""
        try:
            chat_files = [f for f in os.listdir(self.chat_history_dir) if f.endswith('.json')]
            if not chat_files:
                print(f"{Fore.YELLOW}没有已保存的聊天记录{Style.RESET_ALL}")
                return
            
            print(f"{Fore.GREEN}已保存的聊天记录:{Style.RESET_ALL}")
            for i, file in enumerate(chat_files, 1):
                # 获取文件修改时间
                file_path = os.path.join(self.chat_history_dir, file)
                mod_time = os.path.getmtime(file_path)
                mod_time_str = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(mod_time))
                
                # 去掉.json扩展名显示
                chat_name = file[:-5]  # 移除".json"
                print(f"{Fore.GREEN}{i}. {chat_name} (保存时间: {mod_time_str}){Style.RESET_ALL}")
        except Exception as e:
            print(f"{Fore.RED}列出聊天记录失败: {e}{Style.RESET_ALL}")
    
    def load_chat_history(self, name):
        """加载指定的聊天记录"""
        try:
            file_path = os.path.join(self.chat_history_dir, f"{name}.json")
            if not os.path.exists(file_path):
                print(f"{Fore.RED}聊天记录 '{name}' 不存在{Style.RESET_ALL}")
                return False
            
            with open(file_path, 'r', encoding='utf-8') as f:
                chat_data = json.load(f)
            
            # 恢复聊天记录历史到共享历史
            self.shared_conversation_history = chat_data.get("conversation", [])  # 使用共享历史
            print(f"{Fore.GREEN}已加载聊天记录: {name}{Style.RESET_ALL}")
            return True
        except Exception as e:
            print(f"{Fore.RED}加载聊天记录失败: {e}{Style.RESET_ALL}")
            return False
    
    def show_help(self):
        """显示帮助信息"""
        help_file_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "HELP.md")
        
        if os.path.exists(help_file_path):
            try:
                with open(help_file_path, 'r', encoding='utf-8') as f:
                    help_content = f.read()
                print(help_content)
            except Exception as e:
                print(f"读取帮助文件失败: {e}")
                self._show_basic_help()
        else:
            self._show_basic_help()
    
    def show_plugin_help(self, plugin_name):
        """显示特定插件的帮助信息"""
        # 首先检查是否为AI引擎插件
        if plugin_name in self.engines:
            engine = self.engines[plugin_name]
            print(f"{Fore.GREEN}AI引擎 '{plugin_name}' 的帮助信息:{Style.RESET_ALL}")
            
            # 显示引擎名称
            engine_name = getattr(engine, 'name', plugin_name)
            print(f"{Fore.GREEN}引擎名称: {engine_name}{Style.RESET_ALL}")
            
            # 如果引擎有提供帮助信息的方法,调用它
            if hasattr(engine, 'get_help_info'):
                help_info = engine.get_help_info()
                if isinstance(help_info, str):
                    print(f"{Fore.GREEN}帮助信息:{Style.RESET_ALL}")
                    print(help_info)
                elif isinstance(help_info, dict):
                    for key, value in help_info.items():
                        print(f"{Fore.GREEN}{key}: {value}{Style.RESET_ALL}")
            else:
                # 显示引擎特定命令信息
                print(f"{Fore.GREEN}可用命令:{Style.RESET_ALL}")
                print(f"  /engine.{plugin_name} <命令> - 执行{plugin_name}引擎的特定命令")
                print(f"{Fore.GREEN}示例:{Style.RESET_ALL}")
                print(f"  /engine.{plugin_name} help - 查看{plugin_name}引擎的详细帮助")
            
            return
        
        # 查找匹配的插件
        for tool in self.plugin_manager.tools:
            # 检查插件名称是否匹配
            if tool.get('name') == plugin_name:
                # 显示插件帮助信息
                print(f"{Fore.GREEN}插件 '{plugin_name}' 的帮助信息:{Style.RESET_ALL}")
                
                # 显示插件描述
                description = tool.get('description', '无描述')
                print(f"{Fore.GREEN}描述: {description}{Style.RESET_ALL}")
                
                # 显示插件用法
                if 'usage' in tool:
                    print(f"{Fore.GREEN}用法:{Style.RESET_ALL}")
                    print(f"  {tool['usage']}")
                else:
                    print(f"{Fore.YELLOW}该插件未提供具体用法信息{Style.RESET_ALL}")
                
                # 显示插件关键词
                if 'keywords' in tool:
                    keywords = tool['keywords']
                    if isinstance(keywords, list):
                        print(f"{Fore.GREEN}关键词: {', '.join(keywords)}{Style.RESET_ALL}")
                    else:
                        print(f"{Fore.GREEN}关键词: {keywords}{Style.RESET_ALL}")
                
                return
        
        # 如果没有找到匹配的插件或引擎
        print(f"{Fore.RED}未找到插件或引擎 '{plugin_name}'{Style.RESET_ALL}")
        # 显示所有可用插件和引擎
        print(f"{Fore.YELLOW}可用AI引擎:{Style.RESET_ALL}")
        for engine_name in self.engines.keys():
            print(f"{Fore.YELLOW}  - {engine_name}{Style.RESET_ALL}")
        
        if self.plugin_manager.tools:
            print(f"{Fore.YELLOW}可用插件:{Style.RESET_ALL}")
            for tool in self.plugin_manager.tools:
                tool_name = tool.get('name', '未知插件')
                tool_description = tool.get('description', '无描述')
                print(f"{Fore.YELLOW}  - {tool_name}: {tool_description}{Style.RESET_ALL}")
        else:
            print(f"{Fore.YELLOW}当前没有加载任何插件{Style.RESET_ALL}")
    
    def _show_basic_help(self):
        """显示基本帮助信息"""
        help_text = """
小狸 Pro-CLI 帮助信息
==================

基本命令:
  /help              - 显示此帮助信息
  /help <插件名>      - 显示特定插件的帮助信息
  /quit              - 退出程序
  /model <引擎名>     - 切换AI引擎 (当前支持: """
        
        # 动态添加可用引擎
        available_engines = []
        for engine_name in self.engines.keys():
            available_engines.append(engine_name)
        
        help_text += ", ".join(available_engines) + ")"

        help_text += """

文件操作命令:
  /file.read <文件名> [行数] - 直接读取文件内容, 可指定读取行数

引擎管理命令:
  /engine list       - 查看可用的AI引擎
  /engine switch <引擎名> - 切换AI引擎
  /engine.<命令>     - 执行引擎特定命令(如Ollama引擎的模型切换)

插件命令:
  插件可以注册自定义命令, 使用 /<命令名> 的格式调用

聊天记录命令:
  /chat save <名称>   - 保存当前聊天记录
  /chat list         - 查看所有已保存的聊天记录
  /chat open <名称>   - 加载聊天记录

深度思考处理命令:
  /thinking <内容>    - 处理深度思考AI返回的内容, 只提取回复部分

插件工具:
  AI可以自动调用以下工具来帮助您:

"""
        
        # 显示可用的插件工具
        if self.plugin_manager.tools:
            for tool in self.plugin_manager.tools:
                tool_name = tool.get('name', '未知工具')
                tool_description = tool.get('description', '无描述')
                help_text += f"  {tool_name}: {tool_description}\n"
                if 'usage' in tool:
                    help_text += f"    用法: {tool['usage']}\n"
        else:
            help_text += "  当前没有可用的工具插件\n"
        
        help_text += """
使用说明:
  - 直接输入自然语言与AI对话
  - AI会根据您的请求自动决定是否需要调用工具
  - 工具调用结果会显示在屏幕上
  - 可以随时保存和加载聊天记录
  - 使用/thinking命令可以处理深度思考AI返回的内容, 只显示回复部分
"""
        
        print(help_text)
    
    def run(self):
        """运行CLI"""
        # 获取机器码作为用户ID
        import uuid
        self.user_id = str(uuid.getnode())
        
        print(f"{Fore.GREEN}小狸 Pro-CLI 已启动!{Style.RESET_ALL}")
        print(f"{Fore.GREEN}用户ID: {self.user_id}{Style.RESET_ALL}")
        print(f"{Fore.GREEN}输入 '/help' 查看帮助信息{Style.RESET_ALL}")
        print(f"{Fore.GREEN}输入 '/quit' 退出程序{Style.RESET_ALL}")
        print(f"{Fore.GREEN}输入 '/engine list' 查看可用AI引擎{Style.RESET_ALL}")
        print(f"{Fore.GREEN}输入 '/engine switch <引擎名>' 切换AI引擎{Style.RESET_ALL}")
        print(f"{Fore.GREEN}输入 '/file.read <文件名> [行数]' 直接读取文件内容{Style.RESET_ALL}")
        print(f"{Fore.GREEN}输入 '/chat save <名称>' 保存当前聊天记录{Style.RESET_ALL}")
        print(f"{Fore.GREEN}输入 '/chat list' 查看所有已保存的聊天记录{Style.RESET_ALL}")
        print(f"{Fore.GREEN}输入 '/chat open <名称>' 加载聊天记录{Style.RESET_ALL}")
        print(f"{Fore.GREEN}当前使用的AI引擎: {getattr(self.current_engine, 'name', 'spark')}{Style.RESET_ALL}")
        
        # 显示已加载的引擎
        loaded_engines = list(self.engines.keys())
        if len(loaded_engines) > 1:
            print(f"{Fore.GREEN}已加载的AI引擎: {', '.join(loaded_engines)}{Style.RESET_ALL}")
        
        print(f"{Fore.GREEN}{'-' * 50}{Style.RESET_ALL}")
        
        while True:
            try:
                user_input = input(f"\n{Fore.WHITE}> {Style.RESET_ALL}").strip()
                
                # 处理命令
                if user_input == '/quit':
                    print(f"{Fore.GREEN}再见!{Style.RESET_ALL}")
                    break
                
                if user_input == '/help':
                    self.show_help()
                    continue
                
                if user_input.startswith('/help '):
                    # 处理 /help <插件名> 命令
                    plugin_name = user_input[6:].strip()  # 移除 '/help '
                    self.show_plugin_help(plugin_name)
                    continue
                
                # 处理引擎相关命令
                if user_input.startswith('/engine '):
                    engine_command = user_input[8:].strip()  # 移除 '/engine '
                    
                    if engine_command.startswith('list'):
                        # 显示可用引擎
                        print(f"{Fore.GREEN}可用的AI引擎:{Style.RESET_ALL}")
                        for engine_name in self.engines.keys():
                            status = " (当前使用)" if engine_name == getattr(self.current_engine, 'name', 'spark') else ""
                            print(f"{Fore.GREEN}  - {engine_name}{status}{Style.RESET_ALL}")
                        continue
                    
                    elif engine_command.startswith('switch '):
                        # 切换引擎
                        engine_name = engine_command[7:].strip()  # 移除 'switch '
                        if engine_name:
                            self.switch_engine(engine_name)
                        else:
                            print(f"{Fore.RED}请提供引擎名称.用法: /engine switch <引擎名>{Style.RESET_ALL}")
                        continue
                    
                    else:
                        print(f"{Fore.RED}未知的引擎命令.可用命令: list, switch{Style.RESET_ALL}")
                        continue
                
                # 处理引擎特定命令(如Ollama引擎的模型切换)
                if user_input.startswith('/engine.'):
                    engine_command = user_input[8:].strip()  # 移除 '/engine.'
                    if not self.handle_engine_command(engine_command):
                        print(f"{Fore.RED}当前引擎不支持该命令或命令执行失败{Style.RESET_ALL}")
                    continue
                
                # 处理文件读取命令
                if user_input.startswith('/file.read '):
                    # 解析命令参数
                    args = user_input[11:].strip()  # 移除 '/file.read '
                    parts = args.split(' ', 2)
                    
                    if len(parts) < 1:
                        print(f"{Fore.RED}请提供文件名.用法: /file.read <文件名> [行数]{Style.RESET_ALL}")
                        continue
                    
                    filename = parts[0]
                    max_lines = None
                    
                    if len(parts) >= 2:
                        try:
                            max_lines = int(parts[1])
                            if max_lines <= 0:
                                print(f"{Fore.RED}行数必须是正整数{Style.RESET_ALL}")
                                continue
                        except ValueError:
                            print(f"{Fore.RED}行数必须是正整数{Style.RESET_ALL}")
                            continue
                    
                    # 调用文件管理插件读取文件
                    result = self._read_file_direct(filename, max_lines)
                    print(f"{Fore.GREEN}{result}{Style.RESET_ALL}")
                    continue
                
                # 处理聊天记录命令
                if user_input.startswith('/chat '):
                    chat_command = user_input[6:].strip()  # 移除 '/chat '
                    
                    if chat_command.startswith('save '):
                        name = chat_command[5:].strip()  # 移除 'save '
                        if name:
                            self.save_chat_history(name)
                        else:
                            print(f"{Fore.RED}请提供聊天记录名称.用法: /chat save <名称>{Style.RESET_ALL}")
                        continue
                    
                    elif chat_command == 'list':
                        self.list_chat_history()
                        continue
                    
                    elif chat_command.startswith('open '):
                        name = chat_command[5:].strip()  # 移除 'open '
                        if name:
                            self.load_chat_history(name)
                        else:
                            print(f"{Fore.RED}请提供聊天记录名称.用法: /chat open <名称>{Style.RESET_ALL}")
                        continue
                    
                    else:
                        print(f"{Fore.RED}未知的聊天命令.可用命令: save, list, open{Style.RESET_ALL}")
                        continue
                
                # 处理 /about 命令
                if user_input == '/about':
                    self._read_about_file()
                    continue
                
                # 处理插件命令
                if user_input.startswith('/'):
                    command_parts = user_input[1:].split(' ', 1)  # 移除 '/' 并分割命令和参数
                    command = command_parts[0]
                    args = command_parts[1] if len(command_parts) > 1 else ""
                    
                    if command in self.plugin_commands:
                        try:
                            result = self.plugin_commands[command](args)
                            if result:
                                print(f"{Fore.GREEN}{result}{Style.RESET_ALL}")
                        except Exception as e:
                            print(f"{Fore.RED}插件命令执行失败: {e}{Style.RESET_ALL}")
                        continue
                
                # 处理深度思考AI回复命令
                if user_input.startswith('/thinking '):
                    # 专门处理深度思考AI返回的内容，只提取回复部分
                    thinking_input = user_input[10:].strip()  # 移除 '/thinking '
                    processed_response = self.process_thinking_response(thinking_input)
                    
                    # 显示处理后的回复内容并附带用户ID(蓝色)
                    terminal_size = shutil.get_terminal_size()
                    terminal_width = terminal_size.columns
                    user_id_display = f"[用户ID: {self.user_id}]"
                    
                    # 分行处理响应,确保换行符正确显示
                    response_lines = processed_response.split('\n')
                    for i, line in enumerate(response_lines):
                        if i == len(response_lines) - 1:  # 最后一行添加用户ID
                            print(f"{Fore.BLUE}{line} {user_id_display}{Style.RESET_ALL}")
                        else:
                            print(f"{Fore.BLUE}{line}{Style.RESET_ALL}")
                    continue
                
                # 生成AI响应 - 实现完整的工具调用循环
                self.process_conversation(user_input)
                    
            except KeyboardInterrupt:
                # 显示退出信息并附带用户ID
                terminal_size = shutil.get_terminal_size()
                terminal_width = terminal_size.columns
                user_id_display = f"[用户ID: {self.user_id}]"
                print(f"\n{Fore.GREEN}再见! {user_id_display}{Style.RESET_ALL}")
                break
            except Exception as e:
                # 显示错误信息并附带用户ID
                terminal_size = shutil.get_terminal_size()
                terminal_width = terminal_size.columns
                user_id_display = f"[用户ID: {self.user_id}]"
                print(f"{Fore.RED}发生错误: {e} {user_id_display}{Style.RESET_ALL}")
    
    def process_conversation(self, user_input):
        """处理完整的对话循环, 支持工具调用循环和AI继续操作循环"""
        # 添加用户输入到共享对话历史
        self.shared_conversation_history.append({
            "role": "user",
            "content": user_input
        })
        
        # 获取插件提示词
        plugin_prompts = self.get_plugin_usage_prompts()
        
        loop_count = 0
        current_input = user_input
        
        while True:  # 移除循环次数限制
            # 生成AI响应,传递插件提示词
            # 添加等待动画
            response = self._generate_response_with_animation(current_input, plugin_prompts=plugin_prompts)
            
            # 使用新的深度思考内容处理方法
            processed_response = self.process_thinking_response(response)
            
            # 检查是否需要调用工具或继续操作
            try:
                # 清理响应内容,移除可能的Markdown代码块标记
                cleaned_response = self._clean_json_response(processed_response)
                
                response_data = json.loads(cleaned_response)
                if isinstance(response_data, dict):
                    # 检查是否需要调用工具
                    if response_data.get('action') == 'use_tool':
                        # 调用工具
                        tool_results = self.process_tool_call(response_data)
                        
                        # 将工具结果作为新的输入传递给AI
                        current_input = f"工具调用结果: {tool_results.get('result', '无结果')}"
                        
                        # 将工具执行结果添加到对话历史
                        self.shared_conversation_history.append({
                            "role": "assistant",
                            "content": f"工具调用结果: {tool_results.get('result', '无结果')}"
                        })
                        
                        # 显示工具执行结果并附带用户ID(带颜色)
                        terminal_size = shutil.get_terminal_size()
                        terminal_width = terminal_size.columns
                        user_id_display = f"[用户ID: {self.user_id}]"
                        
                        # 根据工具执行结果设置颜色
                        result_text = tool_results.get('result', '无结果')
                        if result_text.startswith("错误:") or result_text.startswith("工具执行错误"):
                            # 红色显示错误信息
                            print(f"{Fore.RED}工具执行结果: {result_text} {user_id_display}{Style.RESET_ALL}")
                        else:
                            # 绿色显示成功信息
                            print(f"{Fore.GREEN}工具执行结果: {result_text} {user_id_display}{Style.RESET_ALL}")
                        
                        # 工具调用后继续循环，将结果返回给AI
                        loop_count += 1
                    # 检查是否AI需要继续思考/操作
                    elif (response_data.get('continue') is True or 
                          response_data.get('need_continue') is True or 
                          response_data.get('think_more') is True):
                        # AI需要继续操作，将AI的响应作为新的输入让AI继续思考
                        current_input = processed_response
                        
                        # 将AI的中间响应添加到对话历史
                        self.shared_conversation_history.append({
                            "role": "assistant",
                            "content": processed_response
                        })
                        
                        # 显示AI的中间响应（紫色）
                        terminal_size = shutil.get_terminal_size()
                        terminal_width = terminal_size.columns
                        user_id_display = f"[用户ID: {self.user_id}]"
                        
                        # 分行处理响应,确保换行符正确显示
                        response_lines = processed_response.split('\n')
                        for i, line in enumerate(response_lines):
                            if i == len(response_lines) - 1:  # 最后一行添加用户ID
                                print(f"{Fore.MAGENTA}{line} {user_id_display}{Style.RESET_ALL}")
                            else:
                                print(f"{Fore.MAGENTA}{line}{Style.RESET_ALL}")
                        
                        # 继续循环，让AI继续思考
                        loop_count += 1
                    else:
                        # 检查是否有message字段，如果有则显示
                        message = response_data.get('message')
                        if message:
                            processed_response = message
                            # 将AI响应添加到对话历史
                            self.shared_conversation_history.append({
                                "role": "assistant",
                                "content": processed_response
                            })
                            
                            # 没有工具调用或继续操作,输出最终结果并附带用户ID(蓝色)
                            terminal_size = shutil.get_terminal_size()
                            terminal_width = terminal_size.columns
                            user_id_display = f"[用户ID: {self.user_id}]"
                            
                            # 分行处理响应,确保换行符正确显示
                            response_lines = processed_response.split('\n')
                            for i, line in enumerate(response_lines):
                                if i == len(response_lines) - 1:  # 最后一行添加用户ID
                                    print(f"{Fore.BLUE}{line} {user_id_display}{Style.RESET_ALL}")
                                else:
                                    print(f"{Fore.BLUE}{line}{Style.RESET_ALL}")
                            break
                        else:
                            # 将AI响应添加到对话历史
                            self.shared_conversation_history.append({
                                "role": "assistant",
                                "content": processed_response
                            })
                            
                            # 没有工具调用或继续操作,输出最终结果并附带用户ID(蓝色)
                            terminal_size = shutil.get_terminal_size()
                            terminal_width = terminal_size.columns
                            user_id_display = f"[用户ID: {self.user_id}]"
                            
                            # 分行处理响应,确保换行符正确显示
                            response_lines = processed_response.split('\n')
                            for i, line in enumerate(response_lines):
                                if i == len(response_lines) - 1:  # 最后一行添加用户ID
                                    print(f"{Fore.BLUE}{line} {user_id_display}{Style.RESET_ALL}")
                                else:
                                    print(f"{Fore.BLUE}{line}{Style.RESET_ALL}")
                            break
                else:
                    # 将AI响应添加到对话历史
                    self.shared_conversation_history.append({
                        "role": "assistant",
                        "content": processed_response
                    })
                    
                    # 不是有效的字典格式,输出最终结果并附带用户ID(蓝色)
                    terminal_size = shutil.get_terminal_size()
                    terminal_width = terminal_size.columns
                    user_id_display = f"[用户ID: {self.user_id}]"
                    
                    # 分行处理响应,确保换行符正确显示
                    response_lines = processed_response.split('\n')
                    for i, line in enumerate(response_lines):
                        if i == len(response_lines) - 1:  # 最后一行添加用户ID
                            print(f"{Fore.BLUE}{line} {user_id_display}{Style.RESET_ALL}")
                        else:
                            print(f"{Fore.BLUE}{line}{Style.RESET_ALL}")
                    break
            except json.JSONDecodeError:
                # 将AI响应添加到对话历史
                self.shared_conversation_history.append({
                    "role": "assistant",
                    "content": processed_response
                })
                
                # 不是JSON格式,直接输出并附带用户ID(蓝色)
                terminal_size = shutil.get_terminal_size()
                terminal_width = terminal_size.columns
                user_id_display = f"[用户ID: {self.user_id}]"
                
                # 分行处理响应,确保换行符正确显示
                response_lines = processed_response.split('\n')
                for i, line in enumerate(response_lines):
                    if i == len(response_lines) - 1:  # 最后一行添加用户ID
                        print(f"{Fore.BLUE}{line} {user_id_display}{Style.RESET_ALL}")
                    else:
                        print(f"{Fore.BLUE}{line}{Style.RESET_ALL}")
                break
    
    def _generate_response_with_animation(self, current_input, plugin_prompts=None):
        """生成AI响应并显示等待动画"""
        import threading
        import time
        import sys
        import random
        import os
        
        animation_running = True
        # 用于检测ESC键的标志
        esc_pressed = threading.Event()
        
        # 读取love.txt文件中的句子
        love_sentences = []
        love_file_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "love.txt")
        if os.path.exists(love_file_path):
            try:
                with open(love_file_path, 'r', encoding='utf-8') as f:
                    love_sentences = [line.strip() for line in f.readlines() if line.strip()]
            except Exception as e:
                print(f"读取love.txt文件时出错: {e}")
        
        # 如果没有读取到句子,使用默认句子
        if not love_sentences:
            love_sentences = ["AI正在思考中...", "请稍等片刻...", "正在处理您的请求..."]
        
        def check_for_esc():
            """检测ESC键的输入 - Windows版本"""
            try:
                import msvcrt
                while animation_running:
                    if msvcrt.kbhit():
                        key = msvcrt.getch()
                        # 检测ESC键 (ASCII码 27)
                        if ord(key) == 27:
                            esc_pressed.set()
                            break
                    time.sleep(0.1)  # 避免占用过多CPU
            except ImportError:
                # 对于某些环境中的import错误，可以静默处理
                pass
        
        def show_animation():
            """显示等待动画"""
            last_change_time = time.time()
            current_sentence = random.choice(love_sentences)  # 随机选择初始句子
            
            while animation_running:
                current_time = time.time()
                # 每5秒更换一次句子
                if current_time - last_change_time >= 5:
                    current_sentence = random.choice(love_sentences)  # 随机选择句子
                    last_change_time = current_time
                
                # 显示当前句子和动画字符(紫色)
                animation_chars = "|/-\\"
                char_idx = int((current_time * 10) % len(animation_chars))
                
                # 限制句子长度,避免过长
                if len(current_sentence) > 50:
                    display_sentence = current_sentence[:47] + "..."
                else:
                    display_sentence = current_sentence
                
                print(f"\r{Fore.MAGENTA}{display_sentence} {animation_chars[char_idx]}{Style.RESET_ALL}", end="", flush=True)
                time.sleep(0.1)
        
        # 启动动画线程
        animation_thread = threading.Thread(target=show_animation)
        animation_thread.daemon = True
        animation_thread.start()
        
        # 启动ESC检测线程
        esc_thread = threading.Thread(target=check_for_esc)
        esc_thread.daemon = True
        esc_thread.start()
        
        try:
            # 生成系统提示词
            system_prompt = self._build_system_prompt(plugin_prompts)
            
            # 生成AI响应
            response = self.current_engine.generate_response(current_input, system_prompt=system_prompt)
            
            # 检查是否被ESC键取消
            if esc_pressed.is_set():
                print(f"\n{Fore.YELLOW}[AI请求已取消]{Style.RESET_ALL}")
                return "[AI请求已取消]"
            
            return response
        finally:
            # 停止动画
            animation_running = False
            animation_thread.join()
            esc_thread.join()
            # 清除动画行
            print("\r" + " " * 50 + "\r", end="", flush=True)
    
    def process_thinking_response(self, response):
        """处理深度思考AI返回的内容, 分离思考和回复内容
        这个方法用于处理那些包含思考过程和回复内容的AI响应
        思考内容用当前引擎的特定标记包围，以灰色文本显示给用户但不处理
        """
        try:
            # 尝试解析JSON格式的响应
            response_data = json.loads(response)
            
            # 如果是工具调用，直接返回
            if isinstance(response_data, dict) and response_data.get('action') == 'use_tool':
                return response
            
            # 如果是其他JSON格式，尝试提取回复内容
            # 这里可以根据实际的JSON格式进行调整
            if isinstance(response_data, dict):
                # 假设回复内容在'answer'或'response'字段中
                if 'answer' in response_data:
                    return response_data['answer']
                elif 'response' in response_data:
                    return response_data['response']
                elif 'content' in response_data:
                    return response_data['content']
                else:
                    # 如果没有找到特定字段，返回整个JSON的字符串表示
                    return json.dumps(response_data, ensure_ascii=False, indent=2)
        except json.JSONDecodeError:
            # 不是JSON格式，使用当前引擎的思考标记来分离思考和回复内容
            # 检查当前引擎是否定义了思考标记
            thinking_start_marker = getattr(self.current_engine, 'thinking_start_marker', None)
            thinking_end_marker = getattr(self.current_engine, 'thinking_end_marker', None)
            
            # 如果当前引擎设置了思考标记，则使用引擎特定的标记
            if (thinking_start_marker and thinking_end_marker and 
                thinking_start_marker in response and thinking_end_marker in response):
                
                # 分离思考内容和回复内容
                parts = response.split(thinking_start_marker)
                if len(parts) > 1:
                    # 获取包含结束标记的部分
                    remaining = parts[1]
                    thinking_content = ""
                    reply_content = ""
                    
                    # 检查结束标记
                    if thinking_end_marker in remaining:
                        thinking_part, reply_part = remaining.split(thinking_end_marker, 1)
                        thinking_content = thinking_part.strip()
                        reply_content = reply_part.strip()
                    else:
                        # 如果没有找到结束标记，将剩余部分都视为思考内容
                        thinking_content = remaining.strip()
                        reply_content = ""
                    
                    # 显示思考内容为灰色斜体文本
                    if thinking_content:
                        print(f"{Fore.LIGHTBLACK_EX}{Style.DIM}[思考: {thinking_content}]{Style.RESET_ALL}")
                    
                    # 返回回复内容
                    if reply_content:
                        return reply_content
                    else:
                        return ""  # 如果没有回复内容，返回空字符串
            else:
                # 如果当前引擎没有设置思考标记，使用通用的思考/回复分隔标记
                reply_markers = ["回复:", "Answer:", "answer:", "回复：", "Answer："]
                
                for marker in reply_markers:
                    if marker in response:
                        # 找到标记，提取后面的内容作为回复
                        reply_start = response.find(marker) + len(marker)
                        reply_content = response[reply_start:].strip()
                        # 提取标记前的内容作为思考内容
                        thinking_content = response[:response.find(marker)].strip()
                        
                        # 显示思考内容为灰色斜体文本
                        if thinking_content:
                            print(f"{Fore.LIGHTBLACK_EX}{Style.DIM}[思考: {thinking_content}]{Style.RESET_ALL}")
                        
                        return reply_content
                
                # 如果没有找到标记，检查是否有多段内容用分隔符分开
                separators = ["\n---\n", "\n===\n", "\n---", "\n==="]
                
                for separator in separators:
                    if separator in response:
                        # 找到分隔符，提取后面的内容作为回复
                        parts = response.split(separator, 1)
                        if len(parts) == 2:
                            thinking_content = parts[0].strip()
                            reply_content = parts[1].strip()
                            
                            # 显示思考内容为灰色斜体文本
                            if thinking_content:
                                print(f"{Fore.LIGHTBLACK_EX}{Style.DIM}[思考: {thinking_content}]{Style.RESET_ALL}")
                            
                            return reply_content
                
                # 如果以上方法都不适用，返回原始响应
                return response
    
    def _build_system_prompt(self, plugin_prompts=None):
        """构建系统提示词"""
        # 根据当前引擎构建不同的基础提示词
        if getattr(self.current_engine, 'name', '') == 'spark':
            base_prompt = "你叫小狸,有点可爱的性格,你是一个智能助手,可以根据用户请求决定是否调用工具."
        else:
            base_prompt = "你是一个智能助手,可以根据用户请求决定是否调用工具."
        
        if plugin_prompts:
            return f"""{base_prompt}

可用的工具及其使用方法:
{plugin_prompts}

如果你需要调用工具,请严格按照以下格式返回JSON指令:
{{"action": "use_tool", "tool": "工具名", "args": "参数字符串"}}

如果你需要继续说话,可以返回以下格式的JSON:
{{"continue": true, "message": "需要继续说话的内容"}}

重要规则:
1. 只返回纯JSON,不要添加任何解释文字或Markdown代码块标记(如```json)
2. JSON格式必须完全正确,可以被直接解析
3. args字段必须是字符串,不是对象
4. 参数字符串格式由各工具定义
5. 每次只允许返回一个JSON格式调用工具
6. 输出JSON格式调用工具时不允许解释
7. 请使用\\n来换行
8. 如果需要继续思考,请使用"continue": true的JSON格式

如果你是第一次回应用户，请先介绍自己。
如果你记得之前的对话内容，请在回应中体现出来，保持对话的连贯性。

如果不需要调用工具或继续思考,请直接回复自然语言."""
        else:
            return f"""{base_prompt}

如果你需要调用工具,请严格按照以下格式返回JSON指令:
{{"action": "use_tool", "tool": "工具名", "args": "参数字符串"}}

如果你需要继续说话,可以返回以下格式的JSON:
{{"continue": true, "message": "需要继续说话的内容"}}

重要规则:
1. 只返回纯JSON,不要添加任何解释文字或Markdown代码块标记(如```json)
2. JSON格式必须完全正确,可以被直接解析
3. args字段必须是字符串,不是对象
4. 参数字符串格式由各工具定义
5. 每次只允许返回一个JSON格式调用工具
6. 输出JSON格式调用工具时不允许解释
7. 请使用\\n来换行
8. 如果需要继续思考,请使用"continue": true的JSON格式

如果你是第一次回应用户，请先介绍自己。
如果你记得之前的对话内容，请在回应中体现出来，保持对话的连贯性。

如果不需要调用工具或继续思考,请直接回复自然语言."""
    
    def _read_file_direct(self, filename, max_lines=None):
        """直接读取文件内容, 支持指定行数"""
        try:
            # 检查文件是否存在
            if not os.path.exists(filename):
                return f"错误：文件 '{filename}' 不存在。"
            
            # 检查是否为文件（而非目录）
            if not os.path.isfile(filename):
                return f"错误：'{filename}' 不是一个文件。"
            
            # 读取文件内容
            with open(filename, 'r', encoding='utf-8') as f:
                if max_lines is not None:
                    # 读取指定行数
                    lines = []
                    for i, line in enumerate(f):
                        if i >= max_lines:
                            break
                        lines.append(line.rstrip('\n'))  # 保留行内容但移除换行符
                    
                    content = '\n'.join(lines)
                    if len(lines) < max_lines:
                        info = f"(文件共{len(lines)}行)"
                    else:
                        info = f"(已读取前{max_lines}行)"
                    
                    return f"文件 '{filename}' 的内容 {info}:\n{content}"
                else:
                    # 读取全部内容
                    content = f.read()
                    
                    # 限制输出长度以避免过长的响应
                    if len(content) > 10000:
                        content = content[:10000] + f"\n... (内容已截断, 共{len(content)}字符)"
                    
                    return f"文件 '{filename}' 的内容:\n{content}"
        except UnicodeDecodeError:
            # 如果UTF-8解码失败, 尝试二进制模式获取文件大小等信息
            file_size = os.path.getsize(filename)
            return f"文件 '{filename}' 是二进制文件, 大小: {file_size} 字节。无法直接读取文本内容。"
        except Exception as e:
            return f"读取文件 '{filename}' 失败: {str(e)}"
    
    def _clean_json_response(self, response):
        """清理AI响应中的Markdown代码块标记"""
        # 移除开头的```json标记
        if response.startswith("```json"):
            response = response[7:]  # 移除"```json"
        elif response.startswith("```"):
            response = response[3:]  # 移除"```"
        
        # 移除结尾的```标记
        if response.endswith("```"):
            response = response[:-3]  # 移除"```"
        
        # 移除可能的前后空白字符
        return response.strip()
    
    def get_plugin_usage_prompts(self):
        """获取所有插件的用法提示词"""
        if not self.plugin_manager.tools:
            return "当前没有可用的工具插件."
        
        prompts = []
        for tool in self.plugin_manager.tools:
            # 每个插件应该提供其使用方法
            if 'usage' in tool:  # 插件可以定义usage字段
                prompts.append(tool['usage'])
            elif 'description' in tool:
                # 如果没有usage,则使用描述
                prompts.append(f"{tool['name']}: {tool['description']}")
        
        return "\n".join(prompts) if prompts else "当前没有可用的工具插件."

    def _read_about_file(self):
        """读取并返回about.txt文件的内容，逐字显示"""
        try:
            # 获取项目根目录路径
            project_dir = os.path.dirname(os.path.abspath(__file__))
            about_file_path = os.path.join(project_dir, "about.txt")
            
            # 检查文件是否存在
            if not os.path.exists(about_file_path):
                return "错误：about.txt 文件不存在。"
            
            # 读取文件内容
            with open(about_file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 逐字显示内容
            import sys
            import time
            for char in content:
                sys.stdout.write(char)
                sys.stdout.flush()
                # 根据字符类型调整延迟时间
                if char in ['，', '。', '！', '？', ',', '.', '!', '?', '\n', '\r']:
                    # 标点符号和换行符延迟稍长
                    time.sleep(0.1)
                else:
                    # 其他字符延迟较短
                    time.sleep(0.04)
            
            print()  # 确保最后换行
            
            return ""  # 因为内容已经逐字显示，所以返回空字符串
        except UnicodeDecodeError:
            return "错误：about.txt 文件编码格式不支持。"
        except Exception as e:
            return f"读取 about.txt 文件时发生错误: {str(e)}"


if __name__ == "__main__":
    cli = AICLI()
    cli.run()