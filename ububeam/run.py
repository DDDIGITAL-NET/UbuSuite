#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ububeam.app import main
sys.exit(main())
