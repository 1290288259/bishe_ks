from phe import paillier
import json
import random

class PaillierService:
    def __init__(self):
        """
        初始化 Paillier 服务
        """
        self.public_key = None
        self.private_key = None

    def generate_keys(self, n_length=1024):
        """
        生成公钥和私钥
        :param n_length: 密钥长度
        :return: (public_key, private_key)
        """
        self.public_key, self.private_key = paillier.generate_paillier_keypair(n_length=n_length)
        return self.public_key, self.private_key

    def encrypt(self, value, public_key=None):
        """
        加密数据
        :param value: 待加密的数值 (int or float)
        :param public_key: 公钥对象，如果为 None 则使用实例的公钥
        :return: EncryptedNumber 对象
        """
        if public_key is None:
            public_key = self.public_key
        if public_key is None:
            raise ValueError("公钥未设置")
        return public_key.encrypt(value)

    def decrypt(self, encrypted_value, private_key=None):
        """
        解密数据
        :param encrypted_value: EncryptedNumber 对象
        :param private_key: 私钥对象，如果为 None 则使用实例的私钥
        :return: 解密后的数值
        """
        if private_key is None:
            private_key = self.private_key
        if private_key is None:
            raise ValueError("私钥未设置")
        return private_key.decrypt(encrypted_value)

    def add(self, encrypted_value1, encrypted_value2):
        """
        同态加法: E(a) + E(b) = E(a + b)
        :param encrypted_value1: EncryptedNumber 对象
        :param encrypted_value2: EncryptedNumber 对象
        :return: EncryptedNumber 对象
        """
        return encrypted_value1 + encrypted_value2

    def scalar_mul(self, encrypted_value, scalar):
        """
        标量乘法: E(a) * k = E(a * k)
        :param encrypted_value: EncryptedNumber 对象
        :param scalar: 标量 (int or float)
        :return: EncryptedNumber 对象
        """
        return encrypted_value * scalar

    def get_sum(self, encrypted_list):
        """
        密文求和
        :param encrypted_list: EncryptedNumber 对象列表
        :return: EncryptedNumber 对象 (总和)
        """
        if not encrypted_list:
            return None
        # sum() 函数可以直接用于 EncryptedNumber 列表，因为 phe 支持与 0 (int) 相加
        # sum([E(a), E(b)]) -> 0 + E(a) + E(b) -> E(a+b)
        return sum(encrypted_list)

    def get_average(self, encrypted_list):
        """
        密文求平均
        :param encrypted_list: EncryptedNumber 对象列表
        :return: EncryptedNumber 对象 (平均值)
        """
        if not encrypted_list:
            return None
        sum_val = self.get_sum(encrypted_list)
        return sum_val / len(encrypted_list)

    def privacy_intersection(self, encrypted_target, encrypted_dataset):
        """
        隐私求交 (PSI) - 基于密文差值混淆
        用于判断 encrypted_target 是否存在于 encrypted_dataset 中，而不泄露其他信息。
        
        原理: 
        对于数据集中的每个元素 item:
        1. 计算差值: diff = E(target) - E(item) = E(target - item)
        2. 随机混淆: result = diff * r = E(r * (target - item))
           其中 r 为非零随机大整数。
        
        如果 target == item，则 target - item = 0，result = E(0)。
        如果 target != item，则 result 为随机值的密文。
        
        返回混淆后的密文列表。接收方解密后，若列表中包含 0，则表示 target 存在于数据集中。

        :param encrypted_target: 目标密文 E(target)
        :param encrypted_dataset: 密文数据集列表 [E(item1), E(item2), ...]
        :return: 混淆后的密文列表
        """
        results = []
        for item in encrypted_dataset:
            # 计算差值密文: E(target) - E(item)
            diff = encrypted_target - item
            
            # 生成随机混淆因子 (非零)
            r = random.randint(1, 1000000000)
            
            # 混淆: E((target - item) * r)
            obfuscated = diff * r
            results.append(obfuscated)
        return results

    def serialize_public_key(self, public_key):
        """
        序列化公钥为 JSON 字符串，便于存储
        """
        return json.dumps({'n': public_key.n})

    def deserialize_public_key(self, pub_key_str):
        """
        从 JSON 字符串反序列化公钥
        """
        data = json.loads(pub_key_str)
        return paillier.PaillierPublicKey(n=int(data['n']))

    def serialize_private_key(self, private_key, public_key):
        """
        序列化私钥为 JSON 字符串
        """
        return json.dumps({'p': private_key.p, 'q': private_key.q})

    def deserialize_private_key(self, priv_key_str, public_key):
        """
        从 JSON 字符串反序列化私钥
        """
        data = json.loads(priv_key_str)
        return paillier.PaillierPrivateKey(public_key, int(data['p']), int(data['q']))

    def serialize_encrypted_number(self, encrypted_number):
        """
        序列化加密数字为字符串
        """
        return str(encrypted_number.ciphertext())

    def deserialize_encrypted_number(self, ciphertext_str, public_key):
        """
        从字符串反序列化加密数字
        """
        return paillier.EncryptedNumber(public_key, int(ciphertext_str))

# 全局单例 (可选，视需求而定)
paillier_service = PaillierService()
