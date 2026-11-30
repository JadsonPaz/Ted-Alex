"""RNF05: com até 5.000 clientes e 20.000 itens, consultas e salvamentos devem responder em até 3 segundos."""
import tempfile
import time
import unittest
from pathlib import Path

from afiafacil.models import Cliente, Item, Pedido, Usuario
from afiafacil.persistence import Banco
from afiafacil.services import Sistema

from ._apoio import criar_sistema

LIMITE = 3.0


class TestDesempenho(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._pasta = tempfile.TemporaryDirectory()
        cls.caminho = Path(cls._pasta.name) / "grande.json"
        banco = Banco()
        for n in range(5000):
            cliente = Cliente(f"Cliente {n:04d}", f"(11) 9{n % 10000:04d}-{(n * 7) % 10000:04d}")
            banco.clientes.adicionar(cliente)
            if n < 4000:  # 4.000 pedidos x 5 itens = 20.000 itens
                itens = [Item("Alicate", f"Item {n}-{k}", 15) for k in range(5)]
                banco.pedidos.adicionar(Pedido(cliente, itens))
        cls.banco = banco

    @classmethod
    def tearDownClass(cls):
        cls._pasta.cleanup()

    def medir(self, funcao):
        inicio = time.perf_counter()
        resultado = funcao()
        return time.perf_counter() - inicio, resultado

    def test_dimensao_da_base(self):
        self.assertEqual(len(self.banco.clientes), 5000)
        self.assertEqual(sum(len(p) for p in self.banco.pedidos.listar()), 20000)

    def test_salvar_base_grande(self):
        arm = Banco(self.caminho)
        arm.importar(self.banco.para_dict())
        tempo, _ = self.medir(arm.salvar)
        self.assertLess(tempo, LIMITE)

    def test_carregar_base_grande(self):
        Banco(self.caminho).importar(self.banco.para_dict())
        tempo, banco = self.medir(lambda: Banco(self.caminho))
        self.assertLess(tempo, LIMITE)
        self.assertEqual(len(banco.pedidos), 4000)

    def test_consultas_na_base_grande(self):
        Usuario.ITERACOES = 1000
        sistema = Sistema()
        sistema.banco.importar(self.banco.para_dict())
        admin = sistema.banco.usuarios.adicionar(Usuario.criar("Administrador", "Ana", "ana", "senha123"))
        tempo, achados = self.medir(lambda: sistema.clientes.buscar(admin, "Cliente 4999"))
        self.assertLess(tempo, LIMITE)
        self.assertEqual(len(achados), 1)
        tempo, pedidos = self.medir(lambda: sistema.pedidos.listar(admin, termo="item 3999-4"))
        self.assertLess(tempo, LIMITE)
        self.assertEqual(len(pedidos), 1)
        tempo, _ = self.medir(lambda: sistema.pedidos.resumo_por_status(admin))
        self.assertLess(tempo, LIMITE)

    def test_cadastro_com_gravacao_na_base_grande(self):
        Banco(self.caminho).importar(self.banco.para_dict())
        s = Sistema(self.caminho)
        admin = s.banco.usuarios.adicionar(Usuario.criar("Administrador", "Ana", "ana", "senha123"))
        tempo, _ = self.medir(lambda: s.clientes.cadastrar(admin, "Novo Cliente", "(11) 90000-0001"))
        self.assertLess(tempo, LIMITE)


if __name__ == "__main__":
    unittest.main()
