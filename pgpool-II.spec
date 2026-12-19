%define PG_VER @pgver@
%define PROG_NAME pgpool-II
%define SNAME pgpool
%define PG_NUM %(echo %PG_VER | grep -o '[0-9][0-9]' | head -1)
# 1C edition from p11 (postgresqlNN-1C): its libpq/ecpg packages are libpq5-NN-1C-devel
%define PG_1C %(echo %PG_VER | grep -q -- "-1C$" && echo "-1C" || :)
%define PG_PRO %(echo %PG_VER | grep -q "pro" && echo 1 || echo 0)
%define PG_PREFIX  %([ %PG_PRO -eq 1 ] && echo "/opt/pgpro/1c-%PG_NUM" || echo "%_usr")
%define PG_LIB     %([ %PG_PRO -eq 1 ] && echo "%PG_PREFIX/lib" || echo "%_libdir/pgsql")
%define PG_DATADIR %([ %PG_PRO -eq 1 ] && echo "%PG_PREFIX/share" || echo "%_datadir/pgsql")

%if %PG_NUM > 17
ExcludeArch: %ix86
%endif

%if %PG_PRO
%set_verify_elf_method rpath=relaxed
%endif


Packager:       antioff <nobody@altlinux.org>
Name: %PG_VER-%PROG_NAME
Version: 4.7.4
Release: alt1
Summary: Pgpool is a connection pooling/replication server for PostgreSQL
License: BSD
Group: Databases
# Source git://git.postgresql.org/git/pgpool2.git
Url: http://www.pgpool.net
Source: %PROG_NAME-%version.tar
Source1: pgpool.service
Source2: pgpool.tmpfiles
Source3: pgpool.init
Source4: pgpool.sysconfig
Patch0:  %PROG_NAME-%version-%release.patch

BuildRequires: flex
BuildRequires: libpam-devel
BuildRequires: libmemcached-devel
BuildRequires: libssl-devel
%if %PG_PRO
BuildRequires: %PG_VER-devel
%else
BuildRequires: %PG_VER-server-devel libpq5-%PG_NUM%PG_1C-devel libecpg6-%PG_NUM%PG_1C-devel
%endif

Provides: pgpool2 = %EVR
Conflicts: pgpool2 < %EVR
Requires:  %PG_VER-server

%description
pgpool-II is a inherited project of pgpool (to classify from
pgpool-II, it is sometimes called as pgpool-I). For those of
you not familiar with pgpool-I, it is a multi-functional
middle ware for PostgreSQL that features connection pooling,
replication and load balancing functions. pgpool-I allows a
user to connect at most two PostgreSQL servers for higher
availability or for higher search performance compared to a
single PostgreSQL server.

Postgresql extensions libraries and sql files for pgpool-II.

%prep
%setup -n %PROG_NAME-%version
%autopatch -p1

%build

export CC=%__cc
export CXX=%__cxx

%autoreconf
%if %PG_PRO
# Postgres Pro keeps libpq in %PG_PREFIX/lib (not in ld.so path): link with rpath to it
export LDFLAGS="$LDFLAGS -Wl,-rpath,%PG_PREFIX/lib"
%endif
%configure \
    --disable-static \
    --with-pam \
    --with-openssl \
    $([ %PG_PRO -eq 1 ] || echo --disable-rpath) \
    --with-memcached=%_includedir/libmemcached \
    --with-pgsql=%PG_PREFIX \
    --with-pgsql-includedir=`%PG_PREFIX/bin/pg_config --includedir` \
    --with-pgsql-libdir=`%PG_PREFIX/bin/pg_config --libdir` \
    --sysconfdir=%_sysconfdir/%SNAME

%make_build -j1
%make_build PG_CONFIG=%PG_PREFIX/bin/pg_config -C src/sql/pgpool-recovery
%make_build PG_CONFIG=%PG_PREFIX/bin/pg_config -C src/sql/pgpool-regclass
%make_build PG_CONFIG=%PG_PREFIX/bin/pg_config -C src/sql/pgpool_adm
# html and man pages are shipped prebuilt in the tarball (doc/src/sgml/{html,man1,man8});
# rebuilding them fails on p11 openjade (NAMELEN 44 limit)

%install
%make DESTDIR=%buildroot install
%make PG_CONFIG=%PG_PREFIX/bin/pg_config DESTDIR=%buildroot install -C src/sql/pgpool-recovery
%make PG_CONFIG=%PG_PREFIX/bin/pg_config DESTDIR=%buildroot install -C src/sql/pgpool-regclass
%make PG_CONFIG=%PG_PREFIX/bin/pg_config DESTDIR=%buildroot install -C src/sql/pgpool_adm

mkdir -p %buildroot{%_logdir/%SNAME,%_unitdir,%_initdir,%_tmpfilesdir,%_man1dir,%_man8dir}

install -p -m644 %SOURCE1 %buildroot%_unitdir/%SNAME.service
install -p -m644 %SOURCE2 %buildroot%_tmpfilesdir/%SNAME.conf
install -p -m755 %SOURCE3 %buildroot%_initdir/%SNAME
install -p -m644 -D %SOURCE4 %buildroot%_sysconfdir/sysconfig/%SNAME

mv %buildroot%_sysconfdir/%SNAME/pcp.conf.sample %buildroot%_sysconfdir/%SNAME/pcp.conf
mv %buildroot%_sysconfdir/%SNAME/pgpool.conf.sample %buildroot%_sysconfdir/%SNAME/pgpool.conf
mv %buildroot%_sysconfdir/%SNAME/pool_hba.conf.sample  %buildroot%_sysconfdir/%SNAME/pool_hba.conf
mv %buildroot%_sysconfdir/%SNAME/failover.sh.sample %buildroot%_sysconfdir/%SNAME/failover.sh
mv %buildroot%_sysconfdir/%SNAME/follow_primary.sh.sample %buildroot%_sysconfdir/%SNAME/follow_primary.sh
mv %buildroot%_sysconfdir/%SNAME/pgpool_remote_start.sample %buildroot%_sysconfdir/%SNAME/pgpool_remote_start
mv %buildroot%_sysconfdir/%SNAME/recovery_1st_stage.sample %buildroot%_sysconfdir/%SNAME/recovery_1st_stage

cp doc/src/sgml/man1/* %buildroot%_man1dir/
cp doc/src/sgml/man8/* %buildroot%_man8dir/

rm -f %buildroot%_libdir/*.{a,la}

%post
# Migrate configs from pgpool < 4.2.1
if [ $1 -eq 2 ]; then
    [ ! -f %_sysconfdir/pcp.conf ] || mv -f %_sysconfdir/pcp.conf %_sysconfdir/%SNAME/pcp.conf
    [ ! -f %_sysconfdir/pgpool.conf ] || mv -f %_sysconfdir/pgpool.conf %_sysconfdir/%SNAME/pgpool.conf
    [ ! -f %_sysconfdir/pool_hba.conf ] || mv -f %_sysconfdir/pool_hba.conf %_sysconfdir/%SNAME/pool_hba.conf
    chown root:postgres %_sysconfdir/%SNAME/*
    chmod 640 %_sysconfdir/%SNAME/*
fi
%post_service %SNAME

%preun
%preun_service %SNAME

%files
%doc NEWS COPYING src/sample doc/src/sgml/html
%dir %attr(750,root,postgres) %_sysconfdir/%SNAME
%config(noreplace) %attr(640,root,postgres) %_sysconfdir/%SNAME/*
%config(noreplace) %_sysconfdir/sysconfig/%SNAME

%_initdir/%SNAME
%_unitdir/%SNAME.service
%_tmpfilesdir/%SNAME.conf

%_bindir/*
%_libdir/libpgpoolpcp.so*
%_datadir/%PROG_NAME
%_man1dir/*
%_man8dir/*
%PG_LIB/pgpool*
%PG_DATADIR/extension/pgpool*
%if !%PG_PRO
%_libdir/pgsql/bitcode/pgpool*
%endif

%attr(1775,root,postgres) %dir %_logdir/%SNAME

%changelog
* Sat Dec 19 2026 antioff <nobody@altlinux.org> 4.7.4-alt1
- 4.7.4

* Fri Dec 18 2026 Anton Zamilov <noname@altlinux.org> 4.7.2-alt2
- p11 only: drop p10 (ALT_ID) conditionals
- build for postgresqlNN-1C and postgrespro-1c-18 (PG_NUM, PG_1C from pgver)
- tmpfiles: /run instead of /var/run
- own only pgpool files (not /usr/share/man, /var/log, /opt/pgpro, ...)
- use prebuilt docs from tarball (openjade fails on p11), drop doc BuildRequires

* Tue Jun 16 2026 Anton Zamilov <noname@altlinux.org> 4.7.2-alt1
- new version


* Wed Apr 22 2026 Anton Zamilov <noname@altlinux.org> 4.7.1-alt3
- add postgrespro tag

* Tue Mar 17 2026 Alexei Takaseev <taf@altlinux.org> 4.7.1-alt2
- Use LLVM if it used in PostgreSQL

* Fri Feb 27 2026 Alexei Takaseev <taf@altlinux.org> 4.7.1-alt1
- 4.7.1

