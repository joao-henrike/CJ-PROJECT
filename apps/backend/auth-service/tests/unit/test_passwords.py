"""BcryptPasswordHasher: compatibilidade com os hashes do Node e tempo constante.

Precisa do pacote `bcrypt`; sem ele (ambiente sem a dependência instalada) os testes são pulados.
"""

import importlib.util
import unittest
from unittest import mock

HAS_BCRYPT = importlib.util.find_spec("bcrypt") is not None
# Hash do usuário `cliente1` no seed (db/mariadb/001_schema.sql): senha "teste123".
SEED_HASH = "$2b$10$0p/PSJw7ywK2trOT2CU0g.iBV8CKwfLOLABiGEbSWmSmRzd.Lg1dy"


@unittest.skipUnless(HAS_BCRYPT, "pacote bcrypt nao instalado")
class BcryptPasswordHasherTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        from auth_service.passwords import BcryptPasswordHasher

        self.hasher = BcryptPasswordHasher(rounds=4)  # custo mínimo: o teste fica rápido

    async def test_hash_e_verificacao(self) -> None:
        hashed = await self.hasher.hash("senhaSegura123")
        self.assertTrue(hashed.startswith("$2b$04$"))
        self.assertTrue(await self.hasher.verify("senhaSegura123", hashed))
        self.assertFalse(await self.hasher.verify("outra-senha", hashed))

    async def test_hash_do_seed_confere_com_a_senha_do_seed(self) -> None:
        self.assertTrue(await self.hasher.verify("teste123", SEED_HASH))
        self.assertFalse(await self.hasher.verify("errada", SEED_HASH))

    async def test_hash_2a_gerado_pelo_bcryptjs_continua_valido(self) -> None:
        import bcrypt

        legacy = bcrypt.hashpw(b"senhaLegada", bcrypt.gensalt(rounds=4, prefix=b"2a")).decode()
        self.assertTrue(legacy.startswith("$2a$"))
        self.assertTrue(await self.hasher.verify("senhaLegada", legacy))

    async def test_senhas_acima_de_72_bytes_sao_truncadas_como_no_bcryptjs(self) -> None:
        first_72 = "a" * 72
        long_password = first_72 + "cauda-que-nao-conta"
        hashed = await self.hasher.hash(long_password)
        self.assertTrue(await self.hasher.verify(first_72, hashed))
        self.assertTrue(await self.hasher.verify(long_password, hashed))
        self.assertTrue(await self.hasher.verify(first_72 + "outra-cauda", hashed))
        self.assertFalse(await self.hasher.verify("a" * 71, hashed))

    async def test_truncamento_no_meio_de_caractere_multibyte_nao_levanta_erro(self) -> None:
        password = "a" * 71 + "é" * 10  # o corte em 72 bytes cai no meio de um "é"
        hashed = await self.hasher.hash(password)
        self.assertTrue(await self.hasher.verify(password, hashed))

    async def test_byte_nulo_e_senha_invalida_na_criacao_e_nao_confere_na_verificacao(self) -> None:
        from auth_service.errors import InvalidPasswordError

        with self.assertRaises(InvalidPasswordError):
            await self.hasher.hash("com\x00nulo")
        self.assertFalse(await self.hasher.verify("com\x00nulo", SEED_HASH))

    async def test_sem_hash_nunca_confere_mas_ainda_executa_um_bcrypt(self) -> None:
        with mock.patch("auth_service.passwords.bcrypt.checkpw", wraps=__import__("bcrypt").checkpw) as spy:
            self.assertFalse(await self.hasher.verify("qualquer", None))
            self.assertFalse(await self.hasher.verify("", None))
        self.assertEqual(spy.call_count, 2)  # o custo é pago mesmo sem usuário (tempo constante)

    async def test_hash_armazenado_malformado_nao_derruba_o_login(self) -> None:
        for broken in ("", "nao-e-bcrypt", "$2b$10$curto", "$2z$10$" + "x" * 53):
            with self.subTest(broken=broken):
                self.assertFalse(await self.hasher.verify("teste123", broken))


if __name__ == "__main__":
    unittest.main()
