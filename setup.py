from setuptools import setup
import os
from glob import glob

package_name = 'dangcorp'

setup(
    name=package_name,
    version='0.0.1',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.py')),
        (os.path.join('share', package_name, 'worlds'), glob('worlds/*.sdf')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Dangcorp Maintainer',
    maintainer_email='dangcorp@example.com',
    description='Dangcorp: Danger Control & Response Platform',
    license='Apache-2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'reasoning_agent = dangcorp.reasoning_agent:main',
            'action_controller = dangcorp.action_controller:main',
            'cloud_reporter = dangcorp.cloud_reporter:main',
            'behavior_tree_node = dangcorp.behavior_tree_node:main',
        ],
    },
)
