# SDB-T1..T9 - careful-scratch: scratch test databases.
# A DROP DATABASE whose every target is a zz_* database, in a command whose every Postgres address is the private
# test server localhost:4917 (or 127.0.0.1:4917), passes. Any other database name, port or host, an address the
# hook cannot read (env var, -h, PGHOST), or a DROP TABLE still reaches the guard.
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kitenv  # noqa: E402

HOME = os.path.expanduser("~")
OPS = kitenv.OPS
CWD = OPS + "/worktrees/ship-all"
U = "postgresql://app:app@localhost:4917/"


def decide(cmd, cwd=CWD):
    return kitenv.careful_decide(cmd, cwd)


def node(url, sql):
    return ("node -e \"const pg=require('pg');(async()=>{const c=new pg.Client({connectionString:'" + url +
            "'});await c.connect();await c.query('" + sql + "');await c.end()})()\"")


class ScratchDbs(unittest.TestCase):
    def test_sdb_t1_ship1215_reset_passes(self):
        cmd = ("cd apps/server && " + node(U + "postgres", "drop database if exists zz_ship_all_migrate2") +
               " && " + node(U + "postgres", "create database zz_ship_all_migrate2") + " && cd ../.. && "
               "DATABASE_URL=" + U + "zz_ship_all_migrate2 pnpm db:migrate")
        self.assertEqual(decide(cmd), "pass")

    def test_sdb_t2_psql_loopback_ip_passes(self):
        cmd = "psql postgresql://app:app@127.0.0.1:4917/postgres -c 'drop database if exists zz_t'"
        self.assertEqual(decide(cmd), "pass")

    def test_sdb_t3_other_port_asks(self):
        cmd = node("postgresql://app:app@localhost:4818/postgres", "drop database zz_x")
        self.assertEqual(decide(cmd), "ask")

    def test_sdb_t4_non_zz_name_asks(self):
        self.assertEqual(decide(node(U + "postgres", "drop database dev_db")), "ask")

    def test_sdb_t5_second_address_elsewhere_asks(self):
        cmd = (node(U + "postgres", "drop database zz_x") + " && DATABASE_URL=postgresql://u:p@rds.example.com:5432/"
               "app pnpm db:migrate")
        self.assertEqual(decide(cmd), "ask")

    def test_sdb_t6_host_flag_asks(self):
        cmd = "psql -h db.example.com " + U + "postgres -c 'drop database zz_x'"
        self.assertEqual(decide(cmd), "ask")

    def test_sdb_t7_env_address_asks(self):
        self.assertEqual(decide("psql \"$DATABASE_URL\" -c 'drop database zz_x'"), "ask")

    def test_sdb_t8_drop_table_asks(self):
        self.assertEqual(decide(node(U + "zz_x", "drop table users")), "ask")

    def test_sdb_t9_mixed_names_asks(self):
        cmd = node(U + "postgres", "drop database zz_a") + " && " + node(U + "postgres", "drop database prod")
        self.assertEqual(decide(cmd), "ask")


if __name__ == "__main__":
    unittest.main()
