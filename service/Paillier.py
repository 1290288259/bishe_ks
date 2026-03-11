import ast
import json
import random

from phe import paillier


class PaillierService:
    def __init__(self):
        """
        初始化 Paillier 服务。
        """
        self.public_key = None
        self.private_key = None

    def generate_keys(self, n_length=1024):
        """
        生成公钥和私钥。
        """
        self.public_key, self.private_key = paillier.generate_paillier_keypair(n_length=n_length)
        return self.public_key, self.private_key

    def encrypt(self, value, public_key=None):
        """
        加密数值。
        """
        if public_key is None:
            public_key = self.public_key
        if public_key is None:
            raise ValueError('公钥未设置')
        return public_key.encrypt(value)

    def decrypt(self, encrypted_value, private_key=None):
        """
        解密数值。
        """
        if private_key is None:
            private_key = self.private_key
        if private_key is None:
            raise ValueError('私钥未设置')
        return private_key.decrypt(encrypted_value)

    def add(self, encrypted_value1, encrypted_value2):
        """
        同态加法：E(a) + E(b) = E(a + b)。
        """
        return encrypted_value1 + encrypted_value2

    def scalar_mul(self, encrypted_value, scalar):
        """
        标量乘法：E(a) * k = E(a * k)。
        """
        return encrypted_value * scalar

    def get_sum(self, encrypted_list):
        """
        密文求和。
        """
        if not encrypted_list:
            return None
        return sum(encrypted_list)

    def get_average(self, encrypted_list):
        """
        密文求平均。
        """
        if not encrypted_list:
            return None
        return self.get_sum(encrypted_list) / len(encrypted_list)

    def privacy_intersection(self, encrypted_target, encrypted_dataset):
        """
        基于密文差值和随机扰动实现隐私求交。
        """
        results = []
        for item in encrypted_dataset:
            diff = encrypted_target - item
            random_factor = random.randint(1, 1000000000)
            results.append(diff * random_factor)
        return results

    def serialize_public_key(self, public_key):
        """
        将公钥序列化为 JSON 字符串。
        """
        return json.dumps({'n': str(public_key.n)}, ensure_ascii=False)

    def deserialize_public_key(self, pub_key_str):
        """
        从 JSON 字符串反序列化公钥。
        """
        data = json.loads(pub_key_str)
        return paillier.PaillierPublicKey(n=int(data['n']))

    def serialize_private_key(self, private_key, public_key):
        """
        将私钥序列化为 JSON 字符串。
        """
        _ = public_key
        return json.dumps({'p': str(private_key.p), 'q': str(private_key.q)}, ensure_ascii=False)

    def deserialize_private_key(self, priv_key_str, public_key):
        """
        从 JSON 字符串反序列化私钥。
        """
        data = json.loads(priv_key_str)
        return paillier.PaillierPrivateKey(public_key, int(data['p']), int(data['q']))

    def serialize_encrypted_number(self, encrypted_number):
        """
        序列化密文，额外保存公钥 n，便于后续快速校验公钥是否匹配。
        """
        return json.dumps({
            'c': str(encrypted_number.ciphertext()),
            'e': int(encrypted_number.exponent),
            'n': str(encrypted_number.public_key.n),
        }, ensure_ascii=False)

    def deserialize_encrypted_number(self, ciphertext_str, public_key):
        """
        从字符串反序列化密文，兼容旧格式数据。
        """
        ciphertext_str = ciphertext_str.strip()

        try:
            data = json.loads(ciphertext_str)
        except (json.JSONDecodeError, TypeError):
            if ciphertext_str.startswith('{'):
                try:
                    data = ast.literal_eval(ciphertext_str)
                except Exception as exc:
                    raise ValueError(f'无法解析密文 JSON：{exc}') from exc
            else:
                data = None

        if isinstance(data, dict):
            cipher_key_n = data.get('n')
            if cipher_key_n is not None and int(cipher_key_n) != public_key.n:
                raise ValueError('密文使用的公钥与当前公钥不匹配')

            try:
                cipher_value = int(data['c'])
                exponent_value = int(data['e'])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f'密文字段格式错误：{exc}') from exc

            return paillier.EncryptedNumber(public_key, cipher_value, exponent_value)

        try:
            return paillier.EncryptedNumber(public_key, int(ciphertext_str))
        except ValueError as exc:
            raise ValueError(f'无法解析密文格式：{ciphertext_str[:50]}...') from exc


paillier_service = PaillierService()
