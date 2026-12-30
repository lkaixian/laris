import 'dart:convert';

import 'package:shared_preferences/shared_preferences.dart';

import 'api.dart';
import 'keys.dart';
import 'main.dart' show tr;

/// One person at one LARIS. `device` is the id that server gave this phone for them.
class Account {
  Account(this.server, this.device, {this.signsIn = false, this.name = '', this.org = ''});
  Account.fromJson(Map<String, dynamic> j) : this(j['server'] as String, j['device'] as String, signsIn: j['signs_in'] == true, name: '${j['name'] ?? ''}', org: '${j['org'] ?? ''}');
  final String server, device;
  final bool signsIn;
  String name, org;

  late Api api = Api(server, device); // tests put their own here
  String get host => Uri.parse(server).host;
  String get title => org.isNotEmpty ? org : host;
  String get subtitle => [if (name.isNotEmpty) name, if (org.isNotEmpty) host, if (!signsIn) tr('approves sign-ins only', 'meluluskan log masuk sahaja', '仅用于批准登录', 'உள்நுழைவுகளை மட்டும் அனுமதிக்கும்')].join(', ');
  Map<String, dynamic> toJson() => {'server': server, 'device': device, 'signs_in': signsIn, 'name': name, 'org': org};
}

/// The accounts on this phone, kept in the app's own settings. Nothing in them signs in by itself: that takes the keys and a fingerprint.
class Accounts {
  Accounts(this._p) {
    PhoneKeys.firstServer = _p.getString('first_server') ?? '';
    final raw = _p.getString('accounts');
    if (raw != null) {
      all = [for (final j in jsonDecode(raw) as List) Account.fromJson(j as Map<String, dynamic>)];
      return;
    }
    // up to build 8 there was one, kept as separate settings, with keys that carry no server in their name
    final (s, d) = (_p.getString('server'), _p.getString('device'));
    if (s == null || d == null) return;
    PhoneKeys.firstServer = s;
    _p.setString('first_server', s);
    all = [Account(s, d, signsIn: _p.getBool('signs_in') ?? false)];
    save();
  }
  final SharedPreferences _p;
  List<Account> all = [];

  Account? get current {
    final d = _p.getString('device');
    return all.where((a) => a.device == d).firstOrNull ?? all.firstOrNull;
  }

  Future<void> save() => _p.setString('accounts', jsonEncode(all));
  Future<void> use(Account a) => _p.setString('device', a.device);

  Future<void> add(Account a) async {
    all = [...all.where((x) => x.device != a.device), a];
    await save();
    await use(a);
  }

  /// The keys for a server go with its last account.
  Future<void> remove(Account a) async {
    all = all.where((x) => x.device != a.device).toList();
    await save();
    if (all.any((x) => x.server == a.server)) return;
    await PhoneKeys.reset(a.server);
    if (PhoneKeys.firstServer == a.server) {
      PhoneKeys.firstServer = '';
      await _p.remove('first_server');
    }
  }
}
